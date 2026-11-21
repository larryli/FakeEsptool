/*
 * stub_image.c - Stub upload RAM image, session tracking and OHAI decision
 */

#include "stub_image.h"

#include <string.h>

#include "../fesptool_hal.h"

#define FESP_STUB_MAX_SEGMENT_SIZE (512u * 1024u)
#define FESP_FNV_OFFSET_BASIS 0x811C9DC5u
#define FESP_FNV_PRIME 0x01000193u

typedef struct {
    fesp_chip_type_t chip;
    uint32_t iram_start;
    uint32_t iram_end;
} fesp_iram_range_t;

/* IRAM ranges from docs/PROTOCOL.md appendix M.1.
 * ESP8266: includes IROM cache (0x40000000-0x40100000) where stub executes */
static const fesp_iram_range_t s_iram_ranges[] = {
    {FESP_CHIP_ESP8266, 0x40000000u, 0x40110000u},
    {FESP_CHIP_ESP32, 0x40080000u, 0x400BFFFCu},
    {FESP_CHIP_ESP32S2, 0x40020000u, 0x40070000u},
    {FESP_CHIP_ESP32S3, 0x40370000u, 0x403E0000u},
    {FESP_CHIP_ESP32C2, 0x4037C000u, 0x403C0000u},
    {FESP_CHIP_ESP32C3, 0x4037C000u, 0x403E0000u},
    {FESP_CHIP_ESP32C6, 0x40800000u, 0x40880000u},
};

static bool s_addr_in_iram(uint32_t addr, fesp_chip_type_t chip)
{
    for (size_t i = 0; i < sizeof(s_iram_ranges) / sizeof(s_iram_ranges[0]);
         i++) {
        if (s_iram_ranges[i].chip == chip && addr >= s_iram_ranges[i].iram_start &&
            addr < s_iram_ranges[i].iram_end) {
            return true;
        }
    }
    return false;
}

static uint32_t s_fnv_update(uint32_t hash, const uint8_t *data, uint32_t len)
{
    for (uint32_t i = 0; i < len; i++) {
        hash ^= data[i];
        hash *= FESP_FNV_PRIME;
    }
    return hash;
}

void stub_image_init(fesp_stub_image_t *img)
{
    memset(img, 0, sizeof(*img));
    img->active = -1;
}

void stub_image_close(fesp_stub_image_t *img)
{
    for (int i = 0; i < img->segment_count; i++) {
        if (img->segments[i].data) {
            fesp_hal_mem_free(img->segments[i].data);
            img->segments[i].data = NULL;
        }
    }
    img->segment_count = 0;
    img->active = -1;
}

void stub_image_reset(fesp_stub_image_t *img)
{
    stub_image_close(img);
}

bool stub_image_begin(fesp_stub_image_t *img, uint32_t total, uint32_t blocks,
                      uint32_t block_size, uint32_t addr,
                      fesp_chip_type_t chip_type)
{
    if (total == 0 || total > FESP_STUB_MAX_SEGMENT_SIZE || blocks == 0 ||
        block_size == 0) {
        return false;
    }

    /* Guard against integer overflow in blocks * block_size. */
    if ((uint64_t)blocks * block_size < total) {
        return false;
    }

    /* text segments must target IRAM, data segments DRAM. Only IRAM segments
       can ever be executed, but we still record all uploads. */
    (void)chip_type;
    (void)addr;

    if (img->segment_count >= FESP_STUB_MAX_SEGMENTS) {
        stub_image_reset(img);
    }

    uint8_t *buf = (uint8_t *)fesp_hal_mem_zero_alloc(total);
    if (!buf) {
        return false;
    }

    int idx = img->segment_count++;
    fesp_stub_segment_t *seg = &img->segments[idx];
    seg->addr = addr;
    seg->total = total;
    seg->received = 0;
    seg->next_seq = 0;
    seg->fingerprint = FESP_FNV_OFFSET_BASIS;
    seg->data = buf;
    img->active = idx;
    return true;
}

bool stub_image_data(fesp_stub_image_t *img, uint32_t seq,
                     const uint8_t *payload, uint32_t payload_len)
{
    if (img->active < 0 || !payload) {
        return false;
    }

    fesp_stub_segment_t *seg = &img->segments[img->active];
    if (seq != seg->next_seq || payload_len == 0 ||
        (uint64_t)seg->received + payload_len > seg->total) {
        return false;
    }

    memcpy(seg->data + seg->received, payload, payload_len);
    seg->received += payload_len;
    seg->next_seq++;
    seg->fingerprint = s_fnv_update(seg->fingerprint, payload, payload_len);
    return true;
}

bool stub_image_can_ohai(const fesp_stub_image_t *img, uint32_t entry,
                         fesp_chip_type_t chip_type)
{
    if (!s_addr_in_iram(entry, chip_type)) {
        return false;
    }

    for (int i = 0; i < img->segment_count; i++) {
        const fesp_stub_segment_t *seg = &img->segments[i];
        if (seg->received != seg->total) {
            continue; /* Incomplete upload */
        }
        if (entry >= seg->addr && (uint64_t)entry < (uint64_t)seg->addr + seg->total) {
            return true;
        }
    }
    return false;
}

uint32_t stub_image_entry_fingerprint(const fesp_stub_image_t *img,
                                      uint32_t entry)
{
    for (int i = 0; i < img->segment_count; i++) {
        const fesp_stub_segment_t *seg = &img->segments[i];
        if (seg->received == seg->total && entry >= seg->addr &&
            (uint64_t)entry < (uint64_t)seg->addr + seg->total) {
            return seg->fingerprint;
        }
    }
    return 0;
}
