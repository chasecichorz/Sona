/* sona-keyboard: Num Lock and the typing help (sticky keys, slow keys,
 * bounce keys, mouse keys), set straight in the X server's keyboard (XKB).
 *
 *     sona-keyboard numlock on|off|toggle   switch Num Lock
 *     sona-keyboard numlock                 say "on" or "off"
 *     sona-keyboard typing-help SETTING...  change the typing help
 *     sona-keyboard show                    the typing help as it is now
 *
 * The settings for typing-help, any of them, in any order:
 *
 *     shortcuts on|off      the keyboard's own shortcuts for these
 *                           (Shift five times, Shift held 8 seconds)
 *     sticky on|off         sticky keys
 *     sticky-two-keys on|off   two keys pressed together switch sticky
 *                           keys off again
 *     sticky-lock on|off    a modifier pressed twice stays down
 *     slow MS|off           slow keys: a key counts when held this long
 *     bounce MS|off         bounce keys: a key pressed again within this
 *                           time does not count
 *     mouse on|off          mouse keys: the number pad moves the mouse
 *     mouse-speed DELAY INTERVAL TIME-TO-MAX MAX-SPEED CURVE
 *                           how the mouse keys speed up (the five numbers
 *                           of XKB's MouseKeysAccel; switches it on)
 *     keep                  none of these switch themselves off after a
 *                           while without typing (the keyboard's own
 *                           time-out leaves them alone)
 *
 * All the settings of one call go to the X server in one change.
 *
 * sona-settings (sona-tools/sona-settings) uses it. Before December 2026
 * Sona used xkbset (last changed in 2013) and numlockx (2001) for this;
 * this does the same with the same XKB calls, in one small program that
 * Sona looks after.
 */

#include <X11/Xlib.h>
#include <X11/XKBlib.h>
#include <X11/keysym.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const char *me = "sona-keyboard";

static int usage(void)
{
    fprintf(stderr,
            "usage: %s numlock [on|off|toggle]\n"
            "       %s typing-help SETTING...\n"
            "       %s show\n"
            "(the settings are listed at the top of sona-keyboard.c)\n",
            me, me, me);
    return 2;
}

static Display *open_display(void)
{
    int event, error, reason;
    int major = XkbMajorVersion, minor = XkbMinorVersion;
    Display *dpy = XkbOpenDisplay(NULL, &event, &error, &major, &minor, &reason);
    if (!dpy || reason != XkbOD_Success) {
        fprintf(stderr, "%s: %s\n", me,
                reason == XkbOD_ConnectionRefused ? "no display"
                                                  : "the display has no keyboard extension (XKB)");
        return NULL;
    }
    return dpy;
}

/* The real modifier Num Lock is on (Mod2, as a rule): from the keyboard
 * map's virtual modifier called NumLock, as numlockx did; failing that,
 * from the modifier the Num_Lock key sits on. 0 if there is none. */
static unsigned int numlock_mask(Display *dpy)
{
    unsigned int mask = 0;
    XkbDescPtr xkb = XkbGetKeyboard(dpy, XkbAllComponentsMask, XkbUseCoreKbd);
    if (xkb && xkb->names) {
        for (int i = 0; i < XkbNumVirtualMods && !mask; i++) {
            if (xkb->names->vmods[i] == None)
                continue;
            char *name = XGetAtomName(dpy, xkb->names->vmods[i]);
            if (name && strcmp(name, "NumLock") == 0)
                XkbVirtualModsToReal(xkb, 1u << i, &mask);
            if (name)
                XFree(name);
        }
    }
    if (xkb)
        XkbFreeKeyboard(xkb, 0, True);
    if (mask)
        return mask;
    KeyCode code = XKeysymToKeycode(dpy, XK_Num_Lock);
    XModifierKeymap *map = XGetModifierMapping(dpy);
    if (code && map) {
        for (int m = 0; m < 8; m++)
            for (int k = 0; k < map->max_keypermod; k++)
                if (map->modifiermap[m * map->max_keypermod + k] == code)
                    mask = 1u << m;
    }
    if (map)
        XFreeModifiermap(map);
    return mask;
}

static int numlock(Display *dpy, const char *what)
{
    unsigned int mask = numlock_mask(dpy);
    if (!mask) {
        fprintf(stderr, "%s: this keyboard has no Num Lock\n", me);
        return 1;
    }
    XkbStateRec state;
    if (XkbGetState(dpy, XkbUseCoreKbd, &state) != Success) {
        fprintf(stderr, "%s: the keyboard's state can't be read\n", me);
        return 1;
    }
    int on = (state.locked_mods & mask) != 0;
    if (!what) {
        puts(on ? "on" : "off");
        return 0;
    }
    int want;
    if (strcmp(what, "on") == 0)
        want = 1;
    else if (strcmp(what, "off") == 0)
        want = 0;
    else if (strcmp(what, "toggle") == 0)
        want = !on;
    else
        return usage();
    if (!XkbLockModifiers(dpy, XkbUseCoreKbd, mask, want ? mask : 0)) {
        fprintf(stderr, "%s: Num Lock can't be switched\n", me);
        return 1;
    }
    XSync(dpy, False);
    return 0;
}

/* "on" or "off": 1 or 0, -1 for anything else. */
static int on_off(const char *word)
{
    if (word && strcmp(word, "on") == 0)
        return 1;
    if (word && strcmp(word, "off") == 0)
        return 0;
    return -1;
}

/* A whole number from lo to hi, or -1. */
static long number(const char *word, long lo, long hi)
{
    if (!word || !*word)
        return -1;
    char *end;
    long n = strtol(word, &end, 10);
    if (*end || n < lo || n > hi)
        return -1;
    return n;
}

static void flag(unsigned int *field, unsigned int bit, int on)
{
    if (on)
        *field |= bit;
    else
        *field &= ~bit;
}

static void flag16(unsigned short *field, unsigned short bit, int on)
{
    if (on)
        *field |= bit;
    else
        *field &= (unsigned short)~bit;
}

static int typing_help(Display *dpy, int argc, char **argv)
{
    XkbDescPtr xkb = XkbGetKeyboard(dpy, XkbControlsMask, XkbUseCoreKbd);
    if (!xkb || XkbGetControls(dpy, XkbAllControlsMask, xkb) != Success || !xkb->ctrls) {
        fprintf(stderr, "%s: the keyboard's settings can't be read\n", me);
        return 1;
    }
    XkbControlsPtr c = xkb->ctrls;
    unsigned int which = 0;
    for (int i = 0; i < argc; i++) {
        const char *name = argv[i];
        const char *value = i + 1 < argc ? argv[i + 1] : NULL;
        int on = on_off(value);
        if (strcmp(name, "keep") == 0) {
            /* As "xkbset exp =sticky =slowkeys =bouncekeys =mousekeys
             * =accessx": when the keyboard's time-out comes, these are
             * left as they are. */
            unsigned int bits = XkbStickyKeysMask | XkbSlowKeysMask | XkbBounceKeysMask
                                | XkbMouseKeysMask | XkbAccessXKeysMask;
            c->axt_ctrls_mask &= ~bits;
            c->axt_ctrls_values &= ~bits;
            which |= XkbAccessXTimeoutMask;
            continue;
        }
        if (!value)
            goto bad;
        i++;
        if (strcmp(name, "shortcuts") == 0 && on >= 0) {
            flag(&c->enabled_ctrls, XkbAccessXKeysMask, on);
            which |= XkbControlsEnabledMask;
        } else if (strcmp(name, "sticky") == 0 && on >= 0) {
            flag(&c->enabled_ctrls, XkbStickyKeysMask, on);
            which |= XkbControlsEnabledMask;
        } else if (strcmp(name, "sticky-two-keys") == 0 && on >= 0) {
            flag16(&c->ax_options, XkbAX_TwoKeysMask, on);
            which |= XkbStickyKeysMask;
        } else if (strcmp(name, "sticky-lock") == 0 && on >= 0) {
            flag16(&c->ax_options, XkbAX_LatchToLockMask, on);
            which |= XkbStickyKeysMask;
        } else if (strcmp(name, "slow") == 0) {
            long ms = on == 0 ? 0 : number(value, 1, 65535);
            if (ms < 0)
                goto bad;
            flag(&c->enabled_ctrls, XkbSlowKeysMask, ms > 0);
            which |= XkbControlsEnabledMask;
            if (ms > 0) {
                c->slow_keys_delay = (unsigned short)ms;
                which |= XkbSlowKeysMask;
            }
        } else if (strcmp(name, "bounce") == 0) {
            long ms = on == 0 ? 0 : number(value, 1, 65535);
            if (ms < 0)
                goto bad;
            flag(&c->enabled_ctrls, XkbBounceKeysMask, ms > 0);
            which |= XkbControlsEnabledMask;
            if (ms > 0) {
                c->debounce_delay = (unsigned short)ms;
                which |= XkbBounceKeysMask;
            }
        } else if (strcmp(name, "mouse") == 0 && on >= 0) {
            flag(&c->enabled_ctrls, XkbMouseKeysMask, on);
            which |= XkbControlsEnabledMask;
        } else if (strcmp(name, "mouse-speed") == 0) {
            if (i + 4 >= argc)
                goto bad;
            long delay = number(argv[i], 0, 65535), interval = number(argv[i + 1], 1, 65535),
                 to_max = number(argv[i + 2], 0, 65535), max = number(argv[i + 3], 0, 65535),
                 curve = number(argv[i + 4], -1000, 1000);
            if (delay < 0 || interval < 0 || to_max < 0 || max < 0 || curve < -1000)
                goto bad;
            c->mk_delay = (unsigned short)delay;
            c->mk_interval = (unsigned short)interval;
            c->mk_time_to_max = (unsigned short)to_max;
            c->mk_max_speed = (unsigned short)max;
            c->mk_curve = (short)curve;
            flag(&c->enabled_ctrls, XkbMouseKeysAccelMask, 1);
            which |= XkbControlsEnabledMask | XkbMouseKeysAccelMask;
            i += 4;
        } else {
            goto bad;
        }
        continue;
    bad:
        fprintf(stderr, "%s: not understood: %s%s%s\n", me, name, value ? " " : "",
                value ? value : "");
        XkbFreeKeyboard(xkb, 0, True);
        return 2;
    }
    int ok = which == 0 || XkbSetControls(dpy, which, xkb);
    XSync(dpy, False);
    XkbFreeKeyboard(xkb, 0, True);
    if (!ok) {
        fprintf(stderr, "%s: the keyboard's settings can't be changed\n", me);
        return 1;
    }
    return 0;
}

static int show(Display *dpy)
{
    XkbDescPtr xkb = XkbGetKeyboard(dpy, XkbControlsMask, XkbUseCoreKbd);
    if (!xkb || XkbGetControls(dpy, XkbAllControlsMask, xkb) != Success || !xkb->ctrls) {
        fprintf(stderr, "%s: the keyboard's settings can't be read\n", me);
        return 1;
    }
    XkbControlsPtr c = xkb->ctrls;
    unsigned int e = c->enabled_ctrls;
#define ONOFF(x) ((x) ? "on" : "off")
    printf("shortcuts %s\n", ONOFF(e & XkbAccessXKeysMask));
    printf("sticky %s\n", ONOFF(e & XkbStickyKeysMask));
    printf("sticky-two-keys %s\n", ONOFF(c->ax_options & XkbAX_TwoKeysMask));
    printf("sticky-lock %s\n", ONOFF(c->ax_options & XkbAX_LatchToLockMask));
    if (e & XkbSlowKeysMask)
        printf("slow %u\n", c->slow_keys_delay);
    else
        printf("slow off\n");
    if (e & XkbBounceKeysMask)
        printf("bounce %u\n", c->debounce_delay);
    else
        printf("bounce off\n");
    printf("mouse %s\n", ONOFF(e & XkbMouseKeysMask));
    printf("mouse-speed %s %u %u %u %u %d\n", ONOFF(e & XkbMouseKeysAccelMask), c->mk_delay,
           c->mk_interval, c->mk_time_to_max, c->mk_max_speed, c->mk_curve);
    unsigned int bits = XkbStickyKeysMask | XkbSlowKeysMask | XkbBounceKeysMask
                        | XkbMouseKeysMask | XkbAccessXKeysMask;
    printf("keep %s\n", ONOFF(!(c->axt_ctrls_mask & bits)));
#undef ONOFF
    XkbFreeKeyboard(xkb, 0, True);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc < 2)
        return usage();
    int numlock_call = strcmp(argv[1], "numlock") == 0;
    int typing = strcmp(argv[1], "typing-help") == 0;
    int showing = strcmp(argv[1], "show") == 0;
    if (!numlock_call && !typing && !showing)
        return usage();
    if ((numlock_call && argc > 3) || (showing && argc != 2) || (typing && argc < 3))
        return usage();
    Display *dpy = open_display();
    if (!dpy)
        return 1;
    int r = numlock_call ? numlock(dpy, argc == 3 ? argv[2] : NULL)
            : typing     ? typing_help(dpy, argc - 2, argv + 2)
                         : show(dpy);
    XCloseDisplay(dpy);
    return r;
}
