/*
 * stub_image.h - Stub upload RAM image, session tracking and OHAI decision
 *
 * Tracks the RAM segments uploaded through MEM_BEGIN/MEM_DATA, keeps a
 * fingerprint of the uploaded bytes, and decides whether a MEM_END request
 * should produce the "OHAI" stub-ready handshake.
 *
 * The decision is intentionally conservative: OHAI is only announced when
 * the requested entry point lies inside a fully uploaded segment that is
 * located in the chip's IRAM address range. A random or incomplete upload
 * therefore never enters stub mode.
 */

#ifndef FESP_STUB_IMAGE_H
#define FESP_STUB_IMAGE_H

#include <stdbool.h>
#include <stdint.h>

#include "chip.h"

#define FESP_STUB_MAX_SEGMENTS 8

typedef struct {
    uint32_t addr;          /* Upload start address (physical) */
    uint32_t total;         /* Declared segment size in bytes */
    uint32_t received;      /* Bytes actually received so far */
    uint32_t next_seq;      /* Expected MEM_DATA sequence number */
    uint32_t fingerprint;   /* FNV-1a over the received payload */
    uint8_t *data;          /* Owned buffer, NULL when not allocated */
} fesp_stub_segment_t;

typedef struct {
    fesp_stub_segment_t segments[FESP_STUB_MAX_SEGMENTS];
    int segment_count;
    int active;             /* Index of current segment, -1 when idle */
} fesp_stub_image_t;

void stub_image_init(fesp_stub_image_t *img);
void stub_image_close(fesp_stub_image_t *img);
void stub_image_reset(fesp_stub_image_t *img);

/* Start a new upload segment. Returns false on invalid input or OOM. */
bool stub_image_begin(fesp_stub_image_t *img, uint32_t total, uint32_t blocks,
                      uint32_t block_size, uint32_t addr,
                      fesp_chip_type_t chip_type);

/* Append one MEM_DATA block. Returns false on seq/overflow/checksum error. */
bool stub_image_data(fesp_stub_image_t *img, uint32_t seq,
                     const uint8_t *payload, uint32_t payload_len);

/* Decide whether MEM_END may announce OHAI for this entry point. */
bool stub_image_can_ohai(const fesp_stub_image_t *img, uint32_t entry,
                         fesp_chip_type_t chip_type);

/* Return the fingerprint of the segment containing entry (0 when absent). */
uint32_t stub_image_entry_fingerprint(const fesp_stub_image_t *img,
                                      uint32_t entry);

#endif /* FESP_STUB_IMAGE_H */
