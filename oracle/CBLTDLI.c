/*
 * CBLTDLI: documented-subset IMS DL/I shim for the CardDemo pending-authorization batch oracles.
 *
 * IMS semantics defined by documented-subset shim, not a real IMS. This is a second implementation of
 * the subset that oracle/java/free/carddemo/oracle/Dli.java implements for the online programs, extended
 * with what the batch programs need (GSAM ISRT, CHKP, DLET followed by GN/GNP, hold rules).
 *
 * Database DBPAUTP0 (HIDAM): root PAUTSUM0 (100 bytes, unique sequence field ACCNTID, bytes 1-6) and
 * child PAUTDTL1 (200 bytes, unique sequence field PAUT9CTS, bytes 1-8). Sequence fields are compared
 * as unsigned bytes, so valid positive packed keys come back in numeric order (as in Dli.java).
 *
 * Calls: GU (unqualified, or PAUTSUM0(ACCNTID EQ value)), GN, GNP, ISRT (root; child under the current
 * parent; GSAM PCBs PASFLDBD/PADFLDBD append a fixed record), DLET (segment and its dependents), REPL,
 * CHKP. Status codes: blank, GE, GB, GP, II, DJ, DA, AD (unsupported call).
 *   - A successful get holds the segment; any other call on the database PCB releases the hold, so a
 *     DLET or REPL that is not immediately preceded by a successful get returns DJ (IBM: "You cannot
 *     issue any commands using the same PCB between the retrieval command and the DLET command").
 *   - DLET leaves position after the deleted segment: GN/GNP continue with the next key.
 *   - CHKP loses database position (IBM CHKP command: "cause a loss of database position"); the next
 *     GN starts again at the first root.
 * Pseudo calls from the region driver (oracle/IMSBATCH.cob): ZINI loads $DLI_DATABASE, ZEND writes the
 * after-image to $DLI_AFTER and closes the GSAM files ($DD_PASFILOP, $DD_PADFILOP).
 * Image format: fixed 201-byte records, 'S' + root (100) + 100 spaces, then 'D' + child (200) per child.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <libcob.h>

#define ROOT_LEN 100
#define CHILD_LEN 200
#define ROOT_KEY 6
#define CHILD_KEY 8
#define IMAGE_LEN 201

typedef struct { unsigned char data[CHILD_LEN]; } Child;
typedef struct { unsigned char data[ROOT_LEN]; Child *kids; int nkids, cap; } Root;

static Root *roots;
static int nroots, rcap;
static int positioned, at_end;                       /* GN position */
static int has_root, has_child;                      /* current root / child keys below are valid */
static unsigned char root_key[ROOT_KEY], child_key[CHILD_KEY];
static int hold;                                     /* 0 none, 1 root, 2 child */
static FILE *gsam_root, *gsam_child;

static void status(unsigned char *pcb, const char *code) { memcpy(pcb + 10, code, 2); }

static void feedback(unsigned char *pcb, int level) {
    memcpy(pcb + 8, level == 1 ? "01" : "02", 2);
    memcpy(pcb + 20, level == 1 ? "PAUTSUM0" : "PAUTDTL1", 8);
    int length = level == 1 ? ROOT_KEY : ROOT_KEY + CHILD_KEY;
    unsigned char be[4] = {0, 0, 0, (unsigned char) length};
    memcpy(pcb + 28, be, 4);
    memcpy(pcb + 36, root_key, ROOT_KEY);
    if (level == 2) memcpy(pcb + 36 + ROOT_KEY, child_key, CHILD_KEY);
}

static int find_root(const unsigned char *key, int *exact) {  /* first index with key >= given */
    int i = 0;
    while (i < nroots && memcmp(roots[i].data, key, ROOT_KEY) < 0) i++;
    *exact = i < nroots && memcmp(roots[i].data, key, ROOT_KEY) == 0;
    return i;
}

static int find_child(Root *r, const unsigned char *key, int *exact) {
    int i = 0;
    while (i < r->nkids && memcmp(r->kids[i].data, key, CHILD_KEY) < 0) i++;
    *exact = i < r->nkids && memcmp(r->kids[i].data, key, CHILD_KEY) == 0;
    return i;
}

static int insert_root(const unsigned char *data) {
    int exact, at = find_root(data, &exact);
    if (exact) return -1;
    if (nroots == rcap) roots = realloc(roots, sizeof(Root) * (rcap = rcap ? rcap * 2 : 16));
    memmove(roots + at + 1, roots + at, sizeof(Root) * (nroots - at));
    memset(roots + at, 0, sizeof(Root));
    memcpy(roots[at].data, data, ROOT_LEN);
    nroots++;
    return at;
}

static int insert_child(Root *r, const unsigned char *data) {
    int exact, at = find_child(r, data, &exact);
    if (exact) return -1;
    if (r->nkids == r->cap) r->kids = realloc(r->kids, sizeof(Child) * (r->cap = r->cap ? r->cap * 2 : 8));
    memmove(r->kids + at + 1, r->kids + at, sizeof(Child) * (r->nkids - at));
    memcpy(r->kids[at].data, data, CHILD_LEN);
    r->nkids++;
    return at;
}

static Root *current_root(void) {
    int exact, at;
    if (!has_root) return NULL;
    at = find_root(root_key, &exact);
    return exact ? roots + at : NULL;
}

static void load(void) {
    const char *path = getenv("DLI_DATABASE");
    unsigned char record[IMAGE_LEN];
    Root *last = NULL;
    FILE *in = path ? fopen(path, "rb") : NULL;
    if (!in) return;
    while (fread(record, 1, IMAGE_LEN, in) == IMAGE_LEN) {
        if (record[0] == 'S') {
            int at = insert_root(record + 1);
            last = at < 0 ? NULL : roots + at;
        } else if (record[0] == 'D' && last) {
            insert_child(last, record + 1);
        }
    }
    fclose(in);
}

static void dump(void) {
    const char *path = getenv("DLI_AFTER");
    unsigned char record[IMAGE_LEN];
    FILE *out = path ? fopen(path, "wb") : NULL;
    if (!out) return;
    for (int i = 0; i < nroots; i++) {
        memset(record, ' ', IMAGE_LEN);
        record[0] = 'S';
        memcpy(record + 1, roots[i].data, ROOT_LEN);
        fwrite(record, 1, IMAGE_LEN, out);
        for (int k = 0; k < roots[i].nkids; k++) {
            record[0] = 'D';
            memcpy(record + 1, roots[i].kids[k].data, CHILD_LEN);
            fwrite(record, 1, IMAGE_LEN, out);
        }
    }
    fclose(out);
}

static void gsam_insert(unsigned char *pcb, unsigned char *io) {
    int child = memcmp(pcb, "PADFLDBD", 8) == 0;
    FILE **file = child ? &gsam_child : &gsam_root;
    if (!*file) {
        const char *path = getenv(child ? "DD_PADFILOP" : "DD_PASFILOP");
        *file = path ? fopen(path, "wb") : NULL;
    }
    if (!*file) { status(pcb, "AO"); return; }
    fwrite(io, 1, child ? CHILD_LEN : ROOT_LEN, *file);
    status(pcb, "  ");
}

static int is_root_ssa(const unsigned char *ssa) { return ssa && memcmp(ssa, "PAUTSUM0", 8) == 0; }
static int is_child_ssa(const unsigned char *ssa) { return ssa && memcmp(ssa, "PAUTDTL1", 8) == 0; }

static void get_root(unsigned char *pcb, unsigned char *io, int at, const char *miss) {
    if (at < 0 || at >= nroots) {
        status(pcb, miss);
        if (miss[1] == 'B') { positioned = 1; at_end = 1; }
        has_child = 0;
        return;
    }
    memcpy(io, roots[at].data, ROOT_LEN);
    memcpy(root_key, roots[at].data, ROOT_KEY);
    positioned = 1; at_end = 0; has_root = 1; has_child = 0; hold = 1;
    feedback(pcb, 1);
    status(pcb, "  ");
}

int CBLTDLI(unsigned char *func, unsigned char *pcb, unsigned char *io, unsigned char *ssa) {
    int params = cob_get_num_params();
    int held = hold, exact, at;
    if (params < 4) ssa = NULL;
    if (memcmp(func, "ZINI", 4) == 0) { load(); return 0; }
    if (memcmp(func, "ZEND", 4) == 0) {
        dump();
        if (gsam_root) fclose(gsam_root);
        if (gsam_child) fclose(gsam_child);
        return 0;
    }
    if (memcmp(pcb, "PASFLDBD", 8) == 0 || memcmp(pcb, "PADFLDBD", 8) == 0) {
        if (memcmp(func, "ISRT", 4) == 0) gsam_insert(pcb, io); else status(pcb, "AD");
        return 0;
    }
    hold = 0;  /* every call on the database PCB releases the hold; a successful get sets it again */
    if (memcmp(func, "CHKP", 4) == 0) {
        positioned = at_end = has_root = has_child = 0;
        status(pcb, "  ");
    } else if (memcmp(func, "GN  ", 4) == 0 && is_root_ssa(ssa)) {
        if (!positioned) at = 0;
        else if (at_end) at = nroots;
        else { at = find_root(root_key, &exact); if (exact) at++; }
        get_root(pcb, io, at, "GB");
    } else if (memcmp(func, "GU  ", 4) == 0 && is_root_ssa(ssa)) {
        if (ssa[8] == '(' && memcmp(ssa + 9, "ACCNTID ", 8) == 0 && memcmp(ssa + 17, "EQ", 2) == 0) {
            at = find_root(ssa + 19, &exact);
            if (!exact) { has_root = has_child = 0; at = -1; }
        } else {
            at = 0;
        }
        get_root(pcb, io, at, "GE");
    } else if (memcmp(func, "GNP ", 4) == 0 && is_child_ssa(ssa)) {
        Root *r = current_root();
        if (!has_root) { status(pcb, "GP"); return 0; }
        if (!r) { status(pcb, "GE"); return 0; }
        at = 0;
        if (has_child) { at = find_child(r, child_key, &exact); if (exact) at++; }
        if (at >= r->nkids) { status(pcb, "GE"); return 0; }
        memcpy(io, r->kids[at].data, CHILD_LEN);
        memcpy(child_key, r->kids[at].data, CHILD_KEY);
        has_child = 1; hold = 2;
        feedback(pcb, 2);
        status(pcb, "  ");
    } else if (memcmp(func, "ISRT", 4) == 0 && is_root_ssa(ssa)) {
        at = insert_root(io);
        if (at < 0) { status(pcb, "II"); return 0; }
        memcpy(root_key, io, ROOT_KEY);
        positioned = 1; at_end = 0; has_root = 1; has_child = 0;
        feedback(pcb, 1);
        status(pcb, "  ");
    } else if (memcmp(func, "ISRT", 4) == 0 && is_child_ssa(ssa)) {
        Root *r = current_root();
        if (!r) { status(pcb, "GE"); return 0; }
        if (insert_child(r, io) < 0) { status(pcb, "II"); return 0; }
        memcpy(child_key, io, CHILD_KEY);
        has_child = 1;
        feedback(pcb, 2);
        status(pcb, "  ");
    } else if (memcmp(func, "DLET", 4) == 0 || memcmp(func, "REPL", 4) == 0) {
        Root *r = current_root();
        int child_held = held == 2 && r && has_child;
        if (!held || !r) { status(pcb, "DJ"); return 0; }
        at = child_held ? find_child(r, child_key, &exact) : find_root(root_key, &exact);
        if (!exact) { status(pcb, "DJ"); return 0; }
        if (memcmp(func, "REPL", 4) == 0) {
            unsigned char *target = child_held ? r->kids[at].data : r->data;
            int key = child_held ? CHILD_KEY : ROOT_KEY;
            if (memcmp(target, io, key) != 0) { status(pcb, "DA"); return 0; }
            memcpy(target, io, child_held ? CHILD_LEN : ROOT_LEN);
        } else if (child_held) {
            memmove(r->kids + at, r->kids + at + 1, sizeof(Child) * (r->nkids - at - 1));
            r->nkids--;
        } else {
            free(r->kids);
            memmove(roots + at, roots + at + 1, sizeof(Root) * (nroots - at - 1));
            nroots--;
            has_child = 0;
        }
        status(pcb, "  ");
    } else {
        status(pcb, "AD");
    }
    return 0;
}
