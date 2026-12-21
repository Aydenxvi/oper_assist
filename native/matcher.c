#include "matcher.h"
#include <string.h>

struct graph {
    const uint8_t *request;
    const uint8_t *skill;
    int slots;
    int owner[OPER_MAX_SLOTS];
    uint8_t visited[OPER_MAX_SLOTS];
};

/* A slot is visited at most once per root, bounding recursion by slots + 1.
 * Write only when the rest of the path has succeeded. An unsuccessful
 * attempt leaves every earlier ticket in place. */
static int augment(struct graph *g, int ticket) {
    const uint8_t need = g->request[ticket];

    /* Prefer a free slot to moving an earlier tentative assignment. */
    for (int s = 0; s < g->slots; ++s) {
        if (g->owner[s] == -1 && (g->skill[s] & need)) {
            g->owner[s] = ticket;
            return 1;
        }
    }
    for (int s = 0; s < g->slots; ++s) {
        if (g->visited[s] || !(g->skill[s] & need)) continue;
        g->visited[s] = 1;
        if (augment(g, g->owner[s])) {
            g->owner[s] = ticket;
            return 1;
        }
    }
    return 0;
}

int oper_match(const uint8_t *requests, int count,
               const uint8_t *skills, int slots, int *result) {
    if (count < 0 || slots < 0 || slots > OPER_MAX_SLOTS ||
        (count && (!requests || !result)) || (slots && !skills)) return -1;

    for (int i = 0; i < count; ++i) {
        unsigned int bit = requests[i];
        if (!bit || bit > OPER_LANGUAGES || (bit & (bit - 1u))) return -1;
    }
    struct graph g = {.request = requests, .skill = skills, .slots = slots};
    for (int s = 0; s < slots; ++s) {
        if (!skills[s] || skills[s] > OPER_LANGUAGES) return -1;
        g.owner[s] = -1;
    }

    int matched = 0;
    for (int i = 0; i < count; ++i) {
        result[i] = -1;
        if (matched == slots) continue;
        memset(g.visited, 0, sizeof g.visited);
        matched += augment(&g, i);
    }
    for (int s = 0; s < slots; ++s) {
        if (g.owner[s] >= 0) result[g.owner[s]] = s;
    }
    return matched;
}
