/* A host test of the Hero's journey's file (src/port/sys/journeylog.c, the same in both games),
   built and run by tools/journeylogcheck.py: journeylog CASE HOME. The checker looks at the
   files each case leaves. */
#include <stdio.h>
#include <string.h>
#include "journeylog.h"

const char *rp_blackbox_name;           /* Exhume's replay.c has it in the port */

int main(int argc, char *argv[])
{
    char record[1200];
    const char *how = argc == 3 ? argv[1] : "", *home = argc == 3 ? argv[2] : "";
    int player = strcmp(how, "off") != 0, r;

    snprintf(record, sizeof record, "%s/recordings/20260101-000000/RECORD.OUT", home);
    if (strcmp(how, "norecording")) rp_blackbox_name = record;
    r = journey_open(NULL, home, player, NULL, argv[0]);
    printf("open %d on %d\n", r, journey_on());
    if (strcmp(how, "menu")) {          /* a game is started: its first entries */
        journey_line("[\"new\",1,32,2,0,0,30,0,0]\n");
        journey_line("[\"step\",1,32,3,0,9,30,0,0]\n");
    }
    printf("close %d\n", journey_close());
    return 0;
}
