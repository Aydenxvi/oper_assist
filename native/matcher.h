#ifndef OPER_MATCHER_H
#define OPER_MATCHER_H

#include <stdint.h>

#ifdef _WIN32
#define OPER_API __declspec(dllexport)
#else
#define OPER_API
#endif

#define OPER_MAX_SLOTS 128
#define OPER_LANGUAGES 31u /* bits 0..4: EN, KY, RU, TR, KK */

/*
 * Tickets are ordered by priority, then age. Each request is a single bit,
 * each slot a set of bits. All non-empty arrays must be valid, non-overlapping
 * buffers of the specified lengths. Output is a zero-based slot per request
 * or -1 if unmatched. Returns the match count, or -1 on invalid input.
 */
OPER_API int oper_match(const uint8_t *requests, int count,
                        const uint8_t *skills, int slots, int *result);

#endif
