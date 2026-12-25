/* The Hero's journey: a log of where the player was, square by square, and what happened on the
   way (docs/JOURNEY.md in this repository's docs folder). The game calls it through port-only
   lines (#ifndef __TURBOC__), so the DOS bytes are untouched; main.c says where the log goes.

   It only reads. Nothing here may change the game, or a replay would leave its recording:
     - no random draw, and nothing that loads (get_string, the art and the archives keep caches);
     - no value read through portable.h's hooks (the clock, the keys): the time is the player
       record's own game_clock, which a replay moves as the recording did.

   What is polled, once a pass of the main loop (port_journey_tick): the square and height, the
   hit points, the experience level, and what is carried. The game moves objects in and out of
   the inventory in dozens of places (pick-ups, throws, barter, food, traps, breakage), so the
   carried objects are counted by item id and compared with the last count, which misses none of
   them. The rest is told by the game where it happens (port_journey, port_journey_npc).

   Each entry is a line of JSON for journeylog.c, which writes it, or checks a replay's against
   its recording's. The same file in UW1 and UW2. */
#include "compat.h"
#include "critter.h"
#include "inv.h"
#include "map.h"
#include "motion.h"
#include "object.h"
#include "player.h"
#include "sys.h"
#include "ui.h"
#include "sys/journeylog.h"

/* the ids both games share (items.h) */
#define J_LIT_FIRST     0x094           /* the four lights, lit: their unlit ids are 4 less */
#define J_LIT_LAST      0x097
#define J_BAG_FIRST     0x080           /* sacks, packs, boxes, pouches, map cases and coffers: */
#define J_BAG_LAST      0x08B           /* closed, then open at the next id */
#define J_RUNE_FIRST    0x0E8           /* add_rune: rune n is item 0xE8 + n, bit 7 - (n & 7) of */
#define J_RUNES         24              /* runebag[n / 8] */
#define J_ITEMS         0x200

static const char *const names[JRN_COUNT] = {   /* portgame.h's JRN_ values, in order */
    "start", "step", "new", "save", "restore", "teleport", "level", "death", "resurrect",
    "jail", "dream", "wake", "ending", "kill", "talk", "hurt", "levelup", "get", "lose"
};

/* the last state logged */
static int known;                       /* 0 before the first game, and between games */
static int at_level, at_x, at_y, at_z, last_hp, last_xl;
static int32_t had[J_ITEMS], has[J_ITEMS];

static void entry(int event, int a, int b)
{
    char s[200];
    snprintf(s, sizeof s, "[\"%s\",%d,%d,%d,%d,%lu,%d,%d,%d]\n", names[event], at_level, at_x, at_y, at_z,
             (unsigned long)(player->game_clock >> 8), last_hp, a, b);
    journey_line(s);
}

/* where the player is: the physics' own place, which a step, a teleport and a restore all set */
static void look(void)
{
    at_level = PlayerLevel;
    at_x = PN.x >> 8 & 0x3F;
    at_y = PN.y >> 8 & 0x3F;
    at_z = PN.z >> 6;                   /* in the units of a tile's floor height */
    last_hp = ThePlayer->hp;
}

static void count_one(struct Object far *obj)
{
    int id = OBJ_ITEM(obj);
    if (id >= J_LIT_FIRST && id <= J_LIT_LAST) id -= J_LIT_FIRST - 0x090;
    if (id >= J_BAG_FIRST && id <= J_BAG_LAST) id &= ~1;        /* opening a bag is no news */
    has[id] += OBJ_ISQUANT(obj) && !(obj->ol.f.link & LINK_SPECIAL) && obj->ol.f.link ? obj->ol.f.link : 1;
}

/* an object list and what its containers hold. LEFT bounds the walk, in case a list is a ring */
static void count_list(union Link far *link, int *left)
{
    struct Object far *obj;
    while ((obj = Obj_PtrTMem(link)) != 0 && (*left)-- > 0) {
        count_one(obj);
        if (!OBJ_ISQUANT(obj)) count_list(&obj->ol.link, left);
        link = &obj->qn.link;
    }
}

static void count_carried(void)
{
    int left = NUM_OBJECTS, i;
    memset(has, 0, sizeof has);
    count_list(&ThePlayer->ol.link, &left);
    if (GameInputMode == 1 && CursorObjPtr != 0) {      /* held on the cursor: still the player's */
        count_one(CursorObjPtr);
        if (!OBJ_ISQUANT(CursorObjPtr)) count_list(&CursorObjPtr->ol.link, &left);
    }
    for (i = 0; i < J_RUNES; i++)       /* a rune in the bag is a bit, no longer an object */
        if (player->runebag[i >> 3] >> (7 - (i & 7)) & 1) has[J_RUNE_FIRST + i]++;
}

/* a game begins or is restored: what it holds is where the journey goes on from, not news */
static void baseline(void)
{
    known = 1;
    look();
    last_xl = player->level;
    count_carried();
    memcpy(had, has, sizeof had);
}

/* once a pass of the main loop */
void port_journey_tick(void)
{
    int level, x, y, z, hp, i;
    if (!journey_on()) return;
    /* in the game, on its 3D view, with no move pending */
    if (!in_game || scrnum != 0 || NewPlayerX > 0 || ThePlayer == 0 || PlayerLevel <= 0) return;
    if (!known) {
        baseline();
        entry(JRN_START, 0, 0);
        return;
    }
    level = at_level, x = at_x, y = at_y, z = at_z, hp = last_hp;
    look();
    if (level != at_level || x != at_x || y != at_y || z != at_z) entry(JRN_STEP, 0, 0);
    if (last_hp < hp) entry(JRN_HURT, hp - last_hp, 0);
    if (player->level != last_xl) {
        if (player->level > last_xl) entry(JRN_LEVELUP, player->level, 0);
        last_xl = player->level;
    }
    count_carried();
    if (!memcmp(had, has, sizeof had)) return;
    for (i = 0; i < J_ITEMS; i++)
        if (has[i] < had[i]) entry(JRN_LOSE, i, (int)(had[i] - has[i]));
    for (i = 0; i < J_ITEMS; i++)
        if (has[i] > had[i]) entry(JRN_GET, i, (int)(has[i] - had[i]));
    memcpy(had, has, sizeof had);
}

/* EVENT happened. ARG: the slot of a save or a restore, else 0 */
void port_journey(int event, int arg)
{
    int from = at_level;
    if (!journey_on() || ThePlayer == 0) return;
    if (event == JRN_NEW || event == JRN_RESTORE || !known) baseline();
    else look();
    if (event == JRN_DEATH) last_hp = 0;
    if (event == JRN_TELEPORT && at_level != from) event = JRN_LEVEL;
    entry(event, arg, 0);
    if (event == JRN_ENDING) known = 0;
}

/* EVENT with a creature: its item id and its whoami (0 for one with no name) */
void port_journey_npc(int event, struct Object far *npc)
{
    if (!journey_on() || ThePlayer == 0 || !known) return;
    look();
    entry(event, OBJ_ITEM(npc), npc->whoami);
}
