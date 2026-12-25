/* journeylog.h: the Hero's journey's file (journeylog.c), for main.c and journey.c */
#ifndef JOURNEYLOG_H
#define JOURNEYLOG_H

/* FILE: --journey's, or NULL. PLAYER: a player's run with the setting on, logged in HOME.
   REPLAY: the recording being replayed, or NULL, checked against its log when it has one. SELF:
   argv[0]. -1 if the log cannot be made */
int journey_open(const char *file, const char *home, int player, const char *replay, const char *self);
int journey_on(void);
void journey_line(const char *s);
int journey_close(void);        /* 1 if the replay left its recording's log */

extern const char *rp_blackbox_name;    /* Exhume's replay.c: the session's RECORD.OUT, or NULL */

#endif
