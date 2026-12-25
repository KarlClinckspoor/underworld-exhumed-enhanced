/* The Hero's journey's file (docs/JOURNEY.md): where the log goes, its header, and a replay's
   check against the log of its recording. The game's side, which makes the entries, is
   journey.c; this one sees the host's files, not the game's DOS ones. The same file in UW1 and
   UW2.

   A player's run logs to journeys/YYYYMMDD-HHMMSS.jsonl in the home directory, the name of the
   session's folder in recordings/. The recordings are pruned to the newest few; the logs, a few
   hundred KB for a long session, are all kept. --journey FILE logs any run, a replay too. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include "port.h"
#include "journeylog.h"
#ifdef _WIN32
#include <direct.h>
#define mkdir(p, m) _mkdir(p)
#endif

static FILE *out, *against;
static char header[256];
static char later[1300];              /* a player's log: made at its first entry, once a game is on */
static int begun, differs, ended;       /* ended: the replay is past the recording's log */
static unsigned long entries;           /* those checked against it */

int journey_on(void) { return out || against || later[0]; }

/* which build this is: a hash (FNV-1a, 64 bits) of the program's own file, since a recording is
   only sure to replay exactly on the build that made it */
static const char *build_id(const char *self)
{
    static char id[17];
    static unsigned char buf[65536];
    uint64_t h = 0xcbf29ce484222325ull;
    size_t n, i;
    FILE *f = NULL;
#ifdef _WIN32
    char *exe = NULL;
    if (_get_pgmptr(&exe) == 0 && exe) f = fopen(exe, "rb");
#elif defined(__linux__)
    f = fopen("/proc/self/exe", "rb");
#endif
    if (!f && self) f = fopen(self, "rb");
    if (!f) return "unknown";
    while ((n = fread(buf, 1, sizeof buf, f)) > 0)
        for (i = 0; i < n; i++) h = (h ^ buf[i]) * 0x100000001b3ull;
    fclose(f);
    snprintf(id, sizeof id, "%08lx%08lx", (unsigned long)(h >> 32), (unsigned long)(h & 0xffffffffu));
    return id;
}

/* the name of a session's log: STAMP.jsonl in HOME/journeys */
static void log_path(char *p, size_t n, const char *home, const char *stamp)
{
    snprintf(p, n, "%s/journeys/%.15s.jsonl", home, stamp);
}

/* the log beside the recording RECORD (.../recordings/STAMP/RECORD.OUT -> .../journeys/STAMP.jsonl);
   0 if RECORD is not in such a folder */
static int log_of_recording(char *p, size_t n, const char *record)
{
    char dir[1100], *s, *stamp;
    if (snprintf(dir, sizeof dir, "%s", record) >= (int)sizeof dir) return 0;
    for (s = dir; *s; s++) if (*s == '\\') *s = '/';
    if (!(s = strrchr(dir, '/'))) return 0;
    *s = 0;                                     /* .../recordings/STAMP */
    if (!(s = strrchr(dir, '/'))) return 0;
    *s = 0;
    stamp = s + 1;
    if (strlen(stamp) != 15 || stamp[8] != '-') return 0;
    if (!(s = strrchr(dir, '/')) || strcmp(s + 1, "recordings")) return 0;
    *s = 0;
    log_path(p, n, dir, stamp);
    return 1;
}

static int make_log(const char *file)
{
    FILE *f = fopen(file, "rb");
    if (f) {                                    /* never over another log: it may be the only one */
        fclose(f);
        fprintf(stderr, PORT_NAME ": journey: %s exists already; not overwritten\n", file);
        return -1;
    }
    if (!(out = fopen(file, "wb"))) {
        fprintf(stderr, PORT_NAME ": journey: cannot write %s\n", file);
        return -1;
    }
    fprintf(stderr, PORT_NAME ": journey: logging to %s\n", file);
    return 0;
}

int journey_open(const char *file, const char *home, int player, const char *replay, const char *self)
{
    char path[1300], dir[1100], stamp[16];
    time_t t = time(NULL);
    if (file) {
        if (make_log(file)) return -1;
    } else if (player) {
        snprintf(dir, sizeof dir, "%s/journeys", home);
        mkdir(dir, 0755);
        /* the recording's own stamp, so that the two are found by one name */
        if (!rp_blackbox_name || !log_of_recording(later, sizeof later, rp_blackbox_name)) {
            strftime(stamp, sizeof stamp, "%Y%m%d-%H%M%S", localtime(&t));
            log_path(later, sizeof later, home, stamp);
        }
    }
    if (replay && log_of_recording(path, sizeof path, replay)) against = fopen(path, "rb");
    if (journey_on())
        snprintf(header, sizeof header, "{\"journey\":1,\"game\":\"%.3s\",\"build\":\"%s\",\"fields\":"
                 "[\"event\",\"level\",\"x\",\"y\",\"z\",\"clock\",\"hp\",\"a\",\"b\"]}\n", PORT_NAME, build_id(self));
    return 0;
}

/* a line written at once, so that a crash loses nothing */
static void put(const char *s)
{
    if (!out) return;
    fputs(s, out);
    fflush(out);
}

static void begin(void)
{
    char line[256], *b;
    begun = 1;
    if (later[0]) {
        make_log(later);
        later[0] = 0;
    }
    put(header);
    if (!against) return;
    b = strstr(header, ",\"build\"");           /* up to there: this format, this game */
    if (!fgets(line, sizeof line, against) || strncmp(line, header, (size_t)(b - header))) {
        fprintf(stderr, PORT_NAME ": journey: the recording's log is not one this build reads; the replay is not checked\n");
        fclose(against);
        against = NULL;
    } else if (strcmp(line, header))
        fprintf(stderr, PORT_NAME ": journey: the recording was made by another build of the port\n");
}

void journey_line(const char *s)
{
    char rec[256];
    if (!begun) begin();
    put(s);
    if (!against || differs || ended) return;
    if (!fgets(rec, sizeof rec, against)) ended = 1;
    else if (strcmp(rec, s)) {
        differs = 1;
        fprintf(stderr, PORT_NAME ": journey: THE REPLAY DIFFERS from its recording at entry %lu\n  recorded %s  replayed %s",
                entries + 1, rec, s);
    } else
        entries++;
}

/* A replay may stop a few entries early: the recording's streams end where the window was closed
   or the port crashed. */
int journey_close(void)
{
    char rec[256];
    unsigned long left = 0;
    if (against && !differs) {
        while (!ended && fgets(rec, sizeof rec, against)) left++;
        fprintf(stderr, PORT_NAME ": journey: the replay matches its recording, %lu entries", entries);
        fprintf(stderr, left ? "; the recording's log has %lu more\n" : "\n", left);
    }
    if (against) fclose(against);
    if (out) fclose(out);
    against = out = NULL;
    return differs;
}
