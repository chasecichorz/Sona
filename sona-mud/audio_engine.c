/*
 * sona-mud/audio_engine.c: Native Linux spatial audio mixer for Sona MUD,
 * powered by Valve's open-source Steam Audio HRTF (libphonon, Apache 2.0),
 * libsndfile (WAV/OGG/FLAC/MP3 decoding), and libpulse-simple (PipeWire /
 * PulseAudio output).
 *
 * Exposes a clean C ABI (libsonamudaudio.so) for Python ctypes and LuaAudio:
 *   - Up to 64 simultaneous voices with volume, pan, 3D (x, y, z) position,
 *     pitch/speed, looping, pause, and smooth volume/pan slides.
 *   - Real-time Steam Audio binaural HRTF rendering per voice, plus optional
 *     custom SOFA HRTF loading and live toggle between HRTF (headphones) and
 *     equal-power stereo panning (speakers).
 *   - Offline sm_render_frames() for deterministic testing with no sound card.
 */

#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include <phonon.h>
#include <pulse/error.h>
#include <pulse/simple.h>
#include <sndfile.h>

#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define SM_SAMPLE_RATE 48000
#define SM_FRAME_SIZE 512
#define SM_MAX_VOICES 64
#define SM_MAX_CACHE 256

typedef struct {
    char *path;
    float *mono;     /* mono downmix at SM_SAMPLE_RATE */
    float *left;     /* stereo left at SM_SAMPLE_RATE */
    float *right;    /* stereo right at SM_SAMPLE_RATE */
    int num_frames;
    int channels;    /* original channel count (1 or 2) */
    int refcount;
    uint64_t last_used;
} SMClip;

typedef struct {
    int active;
    int handle;
    SMClip *clip;
    double play_pos;
    int loop;
    int paused;
    int is_ambience;
    int use_3d;
    float vol;
    float target_vol;
    float vol_step;      /* per-sample linear slide */
    float pan;           /* -100..+100 */
    float target_pan;
    float pan_step;      /* per-sample linear slide */
    float x, y, z;       /* Steam Audio coords: +X right, +Y up, -Z forward */
    float pitch;         /* playback speed multiplier (0.25..4.0) */
    IPLBinauralEffect binaural;
} SMVoice;

typedef struct {
    pthread_mutex_t lock;
    IPLContext ipl_ctx;
    IPLAudioSettings audio_settings;
    IPLHRTF hrtf;
    int hrtf_enabled;
    int muted;
    float master_vol;
    float ambience_vol;
    int next_handle;
    uint64_t cache_tick;
    SMClip *cache[SM_MAX_CACHE];
    SMVoice voices[SM_MAX_VOICES];
    /* Pre-allocated scratch buffers for audio thread */
    float mono_in[SM_FRAME_SIZE];
    float bin_out_l[SM_FRAME_SIZE];
    float bin_out_r[SM_FRAME_SIZE];
    float mix_l[SM_FRAME_SIZE];
    float mix_r[SM_FRAME_SIZE];
    float interleaved[SM_FRAME_SIZE * 2];
    /* PipeWire / PulseAudio background playback */
    pa_simple *pa;
    pthread_t thread;
    int thread_running;
    int stop_thread;
} SMEngine;

static float clampf(float v, float lo, float hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static void clip_free(SMClip *c) {
    if (!c) return;
    free(c->path);
    free(c->mono);
    free(c->left);
    free(c->right);
    free(c);
}

static SMClip *clip_decode(const char *path) {
    SF_INFO info;
    memset(&info, 0, sizeof(info));
    SNDFILE *sf = sf_open(path, SFM_READ, &info);
    if (!sf) {
        return NULL;
    }
    if (info.frames <= 0 || info.channels <= 0 || info.samplerate <= 0) {
        sf_close(sf);
        return NULL;
    }
    /* Cap single decoded clip to ~15 minutes at 48kHz to guard RAM */
    sf_count_t src_frames = info.frames;
    if (src_frames > (sf_count_t)info.samplerate * 900) {
        src_frames = (sf_count_t)info.samplerate * 900;
    }
    float *raw = (float *)malloc((size_t)src_frames * (size_t)info.channels * sizeof(float));
    if (!raw) {
        sf_close(sf);
        return NULL;
    }
    sf_count_t got = sf_readf_float(sf, raw, src_frames);
    sf_close(sf);
    if (got <= 0) {
        free(raw);
        return NULL;
    }

    int out_frames = (info.samplerate == SM_SAMPLE_RATE)
        ? (int)got
        : (int)llround((double)got * (double)SM_SAMPLE_RATE / (double)info.samplerate);
    if (out_frames < 1) out_frames = 1;

    SMClip *c = (SMClip *)calloc(1, sizeof(SMClip));
    if (!c) {
        free(raw);
        return NULL;
    }
    c->path = strdup(path);
    c->mono = (float *)malloc((size_t)out_frames * sizeof(float));
    c->left = (float *)malloc((size_t)out_frames * sizeof(float));
    c->right = (float *)malloc((size_t)out_frames * sizeof(float));
    if (!c->path || !c->mono || !c->left || !c->right) {
        free(raw);
        clip_free(c);
        return NULL;
    }
    c->num_frames = out_frames;
    c->channels = (info.channels >= 2) ? 2 : 1;

    double ratio = (double)info.samplerate / (double)SM_SAMPLE_RATE;
    int ch = info.channels;
    for (int i = 0; i < out_frames; i++) {
        double sp = (info.samplerate == SM_SAMPLE_RATE) ? (double)i : (double)i * ratio;
        sf_count_t idx0 = (sf_count_t)sp;
        if (idx0 >= got) idx0 = got - 1;
        sf_count_t idx1 = (idx0 + 1 < got) ? (idx0 + 1) : idx0;
        float frac = (float)(sp - (double)idx0);

        float l0 = raw[idx0 * ch];
        float l1 = raw[idx1 * ch];
        float lv = l0 + (l1 - l0) * frac;

        float rv = lv;
        if (ch >= 2) {
            float r0 = raw[idx0 * ch + 1];
            float r1 = raw[idx1 * ch + 1];
            rv = r0 + (r1 - r0) * frac;
        }
        c->left[i] = lv;
        c->right[i] = rv;
        c->mono[i] = 0.5f * (lv + rv);
    }

    free(raw);
    return c;
}

/* Must be called with e->lock held */
static SMClip *cache_get_or_load(SMEngine *e, const char *path) {
    if (!path || !*path) return NULL;
    for (int i = 0; i < SM_MAX_CACHE; i++) {
        if (e->cache[i] && strcmp(e->cache[i]->path, path) == 0) {
            e->cache[i]->last_used = ++e->cache_tick;
            return e->cache[i];
        }
    }
    /* Decode outside lock? Keep simple: decode under lock is fast for MUD SFX */
    SMClip *c = clip_decode(path);
    if (!c) return NULL;
    c->last_used = ++e->cache_tick;

    int slot = -1;
    uint64_t oldest = UINT64_MAX;
    for (int i = 0; i < SM_MAX_CACHE; i++) {
        if (!e->cache[i]) {
            slot = i;
            break;
        }
        if (e->cache[i]->refcount == 0 && e->cache[i]->last_used < oldest) {
            oldest = e->cache[i]->last_used;
            slot = i;
        }
    }
    if (slot >= 0) {
        if (e->cache[slot]) {
            clip_free(e->cache[slot]);
        }
        e->cache[slot] = c;
    }
    return c;
}

static void release_voice_clip(SMEngine *e, SMVoice *v) {
    if (!v->clip) return;
    SMClip *c = v->clip;
    v->clip = NULL;
    c->refcount--;
    if (c->refcount <= 0) {
        /* If not stored in cache, free immediately */
        int cached = 0;
        for (int i = 0; i < SM_MAX_CACHE; i++) {
            if (e->cache[i] == c) {
                cached = 1;
                break;
            }
        }
        if (!cached) {
            clip_free(c);
        }
    }
}

/* Render one exact SM_FRAME_SIZE stereo block into e->interleaved (lock held). */
static void render_block_locked(SMEngine *e) {
    memset(e->mix_l, 0, sizeof(e->mix_l));
    memset(e->mix_r, 0, sizeof(e->mix_r));

    if (!e->muted) {
        for (int vi = 0; vi < SM_MAX_VOICES; vi++) {
            SMVoice *v = &e->voices[vi];
            if (!v->active || v->paused || !v->clip) continue;

            SMClip *c = v->clip;
            int nframes = c->num_frames;
            if (nframes <= 0) {
                v->active = 0;
                release_voice_clip(e, v);
                continue;
            }

            float bus_gain = v->is_ambience ? e->ambience_vol : e->master_vol;
            int use_hrtf = (e->hrtf_enabled && e->hrtf && v->binaural) ? 1 : 0;

            /* Compute direction and distance attenuation for 3D or panned HRTF */
            IPLVector3 dir = {0.0f, 0.0f, -1.0f};
            float dist_gain = 1.0f;
            if (v->use_3d) {
                float dist = sqrtf(v->x * v->x + v->y * v->y + v->z * v->z);
                if (dist > 1e-4f) {
                    dir.x = v->x / dist;
                    dir.y = v->y / dist;
                    dir.z = v->z / dist;
                    dist_gain = 1.0f / (1.0f + 0.15f * dist);
                }
            } else {
                float pnorm = clampf(v->pan / 100.0f, -1.0f, 1.0f);
                float angle = pnorm * (float)(M_PI * 0.5);
                dir.x = sinf(angle);
                dir.y = 0.0f;
                dir.z = -cosf(angle);
            }

            if (use_hrtf) {
                int ended = 0;
                for (int i = 0; i < SM_FRAME_SIZE; i++) {
                    /* Advance smooth volume slide */
                    if (v->vol_step != 0.0f) {
                        v->vol += v->vol_step;
                        if ((v->vol_step > 0.0f && v->vol >= v->target_vol) ||
                            (v->vol_step < 0.0f && v->vol <= v->target_vol)) {
                            v->vol = v->target_vol;
                            v->vol_step = 0.0f;
                        }
                    }
                    if (v->pan_step != 0.0f) {
                        v->pan += v->pan_step;
                        if ((v->pan_step > 0.0f && v->pan >= v->target_pan) ||
                            (v->pan_step < 0.0f && v->pan <= v->target_pan)) {
                            v->pan = v->target_pan;
                            v->pan_step = 0.0f;
                        }
                    }

                    if (ended) {
                        e->mono_in[i] = 0.0f;
                        continue;
                    }
                    int i0 = (int)v->play_pos;
                    if (i0 >= nframes) {
                        if (v->loop) {
                            v->play_pos = fmod(v->play_pos, (double)nframes);
                            i0 = (int)v->play_pos;
                        } else {
                            ended = 1;
                            e->mono_in[i] = 0.0f;
                            continue;
                        }
                    }
                    int i1 = i0 + 1;
                    if (i1 >= nframes) i1 = v->loop ? 0 : (nframes - 1);
                    float frac = (float)(v->play_pos - (double)i0);
                    float sample = c->mono[i0] + (c->mono[i1] - c->mono[i0]) * frac;
                    e->mono_in[i] = sample * v->vol * bus_gain * dist_gain;
                    v->play_pos += (double)v->pitch;
                }

                float *in_ptrs[1] = {e->mono_in};
                float *out_ptrs[2] = {e->bin_out_l, e->bin_out_r};
                IPLAudioBuffer in_buf = {1, SM_FRAME_SIZE, in_ptrs};
                IPLAudioBuffer out_buf = {2, SM_FRAME_SIZE, out_ptrs};

                IPLBinauralEffectParams params;
                memset(&params, 0, sizeof(params));
                params.direction = dir;
                params.interpolation = IPL_HRTFINTERPOLATION_BILINEAR;
                params.spatialBlend = 1.0f;
                params.hrtf = e->hrtf;
                params.peakDelays = NULL;

                iplBinauralEffectApply(v->binaural, &params, &in_buf, &out_buf);

                for (int i = 0; i < SM_FRAME_SIZE; i++) {
                    e->mix_l[i] += e->bin_out_l[i];
                    e->mix_r[i] += e->bin_out_r[i];
                }

                if (ended) {
                    v->active = 0;
                    release_voice_clip(e, v);
                }
            } else {
                /* Classic equal-power stereo panning (speaker mode) */
                int ended = 0;
                for (int i = 0; i < SM_FRAME_SIZE; i++) {
                    if (v->vol_step != 0.0f) {
                        v->vol += v->vol_step;
                        if ((v->vol_step > 0.0f && v->vol >= v->target_vol) ||
                            (v->vol_step < 0.0f && v->vol <= v->target_vol)) {
                            v->vol = v->target_vol;
                            v->vol_step = 0.0f;
                        }
                    }
                    if (v->pan_step != 0.0f) {
                        v->pan += v->pan_step;
                        if ((v->pan_step > 0.0f && v->pan >= v->target_pan) ||
                            (v->pan_step < 0.0f && v->pan <= v->target_pan)) {
                            v->pan = v->target_pan;
                            v->pan_step = 0.0f;
                        }
                    }

                    int i0 = (int)v->play_pos;
                    if (i0 >= nframes) {
                        if (v->loop) {
                            v->play_pos = fmod(v->play_pos, (double)nframes);
                            i0 = (int)v->play_pos;
                        } else {
                            ended = 1;
                            break;
                        }
                    }
                    int i1 = i0 + 1;
                    if (i1 >= nframes) i1 = v->loop ? 0 : (nframes - 1);
                    float frac = (float)(v->play_pos - (double)i0);
                    float sl = c->left[i0] + (c->left[i1] - c->left[i0]) * frac;
                    float sr = c->right[i0] + (c->right[i1] - c->right[i0]) * frac;

                    float p = v->use_3d ? clampf(dir.x, -1.0f, 1.0f) : clampf(v->pan / 100.0f, -1.0f, 1.0f);
                    float theta = (p + 1.0f) * (float)(M_PI * 0.25);
                    float gl = cosf(theta) * 1.41421356f;
                    float gr = sinf(theta) * 1.41421356f;
                    if (gl > 1.0f) gl = 1.0f;
                    if (gr > 1.0f) gr = 1.0f;
                    float g = v->vol * bus_gain * dist_gain;
                    e->mix_l[i] += sl * gl * g;
                    e->mix_r[i] += sr * gr * g;
                    v->play_pos += (double)v->pitch;
                }
                if (ended) {
                    v->active = 0;
                    release_voice_clip(e, v);
                }
            }
        }
    }

    for (int i = 0; i < SM_FRAME_SIZE; i++) {
        /* Gentle soft limiter so stacked combat sounds never clip harshly */
        e->interleaved[i * 2] = tanhf(e->mix_l[i]);
        e->interleaved[i * 2 + 1] = tanhf(e->mix_r[i]);
    }
}

static void *audio_thread_main(void *arg) {
    SMEngine *e = (SMEngine *)arg;
    float local_buf[SM_FRAME_SIZE * 2];
    for (;;) {
        pthread_mutex_lock(&e->lock);
        if (e->stop_thread) {
            pthread_mutex_unlock(&e->lock);
            break;
        }
        render_block_locked(e);
        memcpy(local_buf, e->interleaved, sizeof(local_buf));
        pthread_mutex_unlock(&e->lock);

        int err = 0;
        if (e->pa) {
            if (pa_simple_write(e->pa, local_buf, sizeof(local_buf), &err) < 0) {
                usleep(10000);
            }
        } else {
            usleep(10000);
        }
    }
    return NULL;
}

static int create_hrtf_locked(SMEngine *e, const char *sofa_path) {
    IPLHRTFSettings hs;
    memset(&hs, 0, sizeof(hs));
    hs.volume = 1.0f;
    hs.normType = IPL_HRTFNORMTYPE_NONE;
    if (sofa_path && *sofa_path) {
        hs.type = IPL_HRTFTYPE_SOFA;
        hs.sofaFileName = sofa_path;
    } else {
        hs.type = IPL_HRTFTYPE_DEFAULT;
    }
    IPLHRTF new_hrtf = NULL;
    IPLerror err = iplHRTFCreate(e->ipl_ctx, &e->audio_settings, &hs, &new_hrtf);
    if (err != IPL_STATUS_SUCCESS || !new_hrtf) {
        return 0;
    }
    if (e->hrtf) {
        iplHRTFRelease(&e->hrtf);
    }
    e->hrtf = new_hrtf;

    /* Recreate binaural effects bound to the active HRTF */
    IPLBinauralEffectSettings bs;
    memset(&bs, 0, sizeof(bs));
    bs.hrtf = e->hrtf;
    for (int i = 0; i < SM_MAX_VOICES; i++) {
        if (e->voices[i].binaural) {
            iplBinauralEffectRelease(&e->voices[i].binaural);
        }
        iplBinauralEffectCreate(e->ipl_ctx, &e->audio_settings, &bs, &e->voices[i].binaural);
    }
    return 1;
}

SMEngine *sm_create(int open_device) {
    SMEngine *e = (SMEngine *)calloc(1, sizeof(SMEngine));
    if (!e) return NULL;
    pthread_mutex_init(&e->lock, NULL);
    e->hrtf_enabled = 1;
    e->muted = 0;
    e->master_vol = 0.85f;
    e->ambience_vol = 0.65f;
    e->next_handle = 1;

    IPLContextSettings cs;
    memset(&cs, 0, sizeof(cs));
    cs.version = STEAMAUDIO_VERSION;
    if (iplContextCreate(&cs, &e->ipl_ctx) != IPL_STATUS_SUCCESS) {
        pthread_mutex_destroy(&e->lock);
        free(e);
        return NULL;
    }

    e->audio_settings.samplingRate = SM_SAMPLE_RATE;
    e->audio_settings.frameSize = SM_FRAME_SIZE;
    if (!create_hrtf_locked(e, NULL)) {
        iplContextRelease(&e->ipl_ctx);
        pthread_mutex_destroy(&e->lock);
        free(e);
        return NULL;
    }

    if (open_device) {
        static const pa_sample_spec ss = {
            .format = PA_SAMPLE_FLOAT32LE,
            .rate = SM_SAMPLE_RATE,
            .channels = 2,
        };
        pa_buffer_attr attr;
        attr.maxlength = (uint32_t)-1;
        attr.tlength = SM_FRAME_SIZE * 2 * sizeof(float) * 3;
        attr.prebuf = (uint32_t)-1;
        attr.minreq = (uint32_t)-1;
        attr.fragsize = (uint32_t)-1;
        int pa_err = 0;
        e->pa = pa_simple_new(NULL, "Sona MUD", PA_STREAM_PLAYBACK, NULL,
                              "Spatial Game Audio", &ss, NULL, &attr, &pa_err);
        if (e->pa) {
            e->thread_running = 1;
            if (pthread_create(&e->thread, NULL, audio_thread_main, e) != 0) {
                e->thread_running = 0;
                pa_simple_free(e->pa);
                e->pa = NULL;
            }
        }
    }
    return e;
}

void sm_destroy(SMEngine *e) {
    if (!e) return;
    if (e->thread_running) {
        pthread_mutex_lock(&e->lock);
        e->stop_thread = 1;
        pthread_mutex_unlock(&e->lock);
        pthread_join(e->thread, NULL);
        e->thread_running = 0;
    }
    if (e->pa) {
        pa_simple_free(e->pa);
        e->pa = NULL;
    }
    for (int i = 0; i < SM_MAX_VOICES; i++) {
        release_voice_clip(e, &e->voices[i]);
        if (e->voices[i].binaural) {
            iplBinauralEffectRelease(&e->voices[i].binaural);
        }
    }
    for (int i = 0; i < SM_MAX_CACHE; i++) {
        clip_free(e->cache[i]);
        e->cache[i] = NULL;
    }
    if (e->hrtf) iplHRTFRelease(&e->hrtf);
    if (e->ipl_ctx) iplContextRelease(&e->ipl_ctx);
    pthread_mutex_destroy(&e->lock);
    free(e);
}

int sm_set_hrtf(SMEngine *e, int enabled) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    e->hrtf_enabled = enabled ? 1 : 0;
    pthread_mutex_unlock(&e->lock);
    return e->hrtf_enabled;
}

int sm_get_hrtf(SMEngine *e) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    int v = e->hrtf_enabled;
    pthread_mutex_unlock(&e->lock);
    return v;
}

int sm_load_sofa(SMEngine *e, const char *sofa_path) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    int ok = create_hrtf_locked(e, sofa_path);
    pthread_mutex_unlock(&e->lock);
    return ok;
}

void sm_set_master_vol(SMEngine *e, float vol) {
    if (!e) return;
    pthread_mutex_lock(&e->lock);
    e->master_vol = clampf(vol, 0.0f, 2.0f);
    pthread_mutex_unlock(&e->lock);
}

void sm_set_ambience_vol(SMEngine *e, float vol) {
    if (!e) return;
    pthread_mutex_lock(&e->lock);
    e->ambience_vol = clampf(vol, 0.0f, 2.0f);
    pthread_mutex_unlock(&e->lock);
}

void sm_set_muted(SMEngine *e, int muted) {
    if (!e) return;
    pthread_mutex_lock(&e->lock);
    e->muted = muted ? 1 : 0;
    pthread_mutex_unlock(&e->lock);
}

static int start_voice_locked(SMEngine *e, const char *path, int loop,
                              int use_3d, float pan, float x, float y, float z,
                              float vol, float pitch, int is_ambience) {
    SMClip *clip = cache_get_or_load(e, path);
    if (!clip) return 0;

    int slot = -1;
    for (int i = 0; i < SM_MAX_VOICES; i++) {
        if (!e->voices[i].active) {
            slot = i;
            break;
        }
    }
    if (slot < 0) {
        /* Steal the oldest non-looping voice if all 64 are busy */
        for (int i = 0; i < SM_MAX_VOICES; i++) {
            if (!e->voices[i].loop) {
                slot = i;
                release_voice_clip(e, &e->voices[i]);
                break;
            }
        }
    }
    if (slot < 0) return 0;

    SMVoice *v = &e->voices[slot];
    v->active = 1;
    v->handle = e->next_handle++;
    if (e->next_handle <= 0) e->next_handle = 1;
    v->clip = clip;
    clip->refcount++;
    v->play_pos = 0.0;
    v->loop = loop ? 1 : 0;
    v->paused = 0;
    v->is_ambience = is_ambience ? 1 : 0;
    v->use_3d = use_3d ? 1 : 0;
    v->vol = clampf(vol, 0.0f, 2.0f);
    v->target_vol = v->vol;
    v->vol_step = 0.0f;
    v->pan = clampf(pan, -100.0f, 100.0f);
    v->target_pan = v->pan;
    v->pan_step = 0.0f;
    v->x = x;
    v->y = y;
    v->z = z;
    v->pitch = clampf(pitch > 0.0f ? pitch : 1.0f, 0.25f, 4.0f);
    if (v->binaural) {
        iplBinauralEffectReset(v->binaural);
    }
    return v->handle;
}

int sm_play(SMEngine *e, const char *path, int loop, float pan, float vol, float pitch, int is_ambience) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    int h = start_voice_locked(e, path, loop, 0, pan, 0.0f, 0.0f, -1.0f, vol, pitch, is_ambience);
    pthread_mutex_unlock(&e->lock);
    return h;
}

int sm_play_3d(SMEngine *e, const char *path, int loop, float x, float y, float z, float vol, float pitch, int is_ambience) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    int h = start_voice_locked(e, path, loop, 1, 0.0f, x, y, z, vol, pitch, is_ambience);
    pthread_mutex_unlock(&e->lock);
    return h;
}

static SMVoice *find_voice_locked(SMEngine *e, int handle) {
    if (handle <= 0) return NULL;
    for (int i = 0; i < SM_MAX_VOICES; i++) {
        if (e->voices[i].active && e->voices[i].handle == handle) {
            return &e->voices[i];
        }
    }
    return NULL;
}

int sm_stop(SMEngine *e, int handle) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        v->active = 0;
        release_voice_clip(e, v);
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

void sm_stop_all(SMEngine *e) {
    if (!e) return;
    pthread_mutex_lock(&e->lock);
    for (int i = 0; i < SM_MAX_VOICES; i++) {
        if (e->voices[i].active) {
            e->voices[i].active = 0;
            release_voice_clip(e, &e->voices[i]);
        }
    }
    pthread_mutex_unlock(&e->lock);
}

int sm_pause(SMEngine *e, int handle, int paused) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) v->paused = paused ? 1 : 0;
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_set_vol(SMEngine *e, int handle, float vol) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        v->vol = clampf(vol, 0.0f, 2.0f);
        v->target_vol = v->vol;
        v->vol_step = 0.0f;
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_set_pan(SMEngine *e, int handle, float pan) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        v->use_3d = 0;
        v->pan = clampf(pan, -100.0f, 100.0f);
        v->target_pan = v->pan;
        v->pan_step = 0.0f;
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_set_pos(SMEngine *e, int handle, float x, float y, float z) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        v->use_3d = 1;
        v->x = x;
        v->y = y;
        v->z = z;
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_set_pitch(SMEngine *e, int handle, float pitch) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) v->pitch = clampf(pitch, 0.25f, 4.0f);
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_slide_vol(SMEngine *e, int handle, float target_vol, float seconds) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        float tv = clampf(target_vol, 0.0f, 2.0f);
        if (seconds <= 0.001f) {
            v->vol = tv;
            v->target_vol = tv;
            v->vol_step = 0.0f;
        } else {
            v->target_vol = tv;
            v->vol_step = (tv - v->vol) / (seconds * (float)SM_SAMPLE_RATE);
        }
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_slide_pan(SMEngine *e, int handle, float target_pan, float seconds) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    SMVoice *v = find_voice_locked(e, handle);
    if (v) {
        float tp = clampf(target_pan, -100.0f, 100.0f);
        v->use_3d = 0;
        if (seconds <= 0.001f) {
            v->pan = tp;
            v->target_pan = tp;
            v->pan_step = 0.0f;
        } else {
            v->target_pan = tp;
            v->pan_step = (tp - v->pan) / (seconds * (float)SM_SAMPLE_RATE);
        }
    }
    pthread_mutex_unlock(&e->lock);
    return v ? 1 : 0;
}

int sm_is_playing(SMEngine *e, int handle) {
    if (!e) return 0;
    pthread_mutex_lock(&e->lock);
    int yes = find_voice_locked(e, handle) != NULL;
    pthread_mutex_unlock(&e->lock);
    return yes;
}

int sm_render_frames(SMEngine *e, float *interleaved_out, int num_frames) {
    if (!e || !interleaved_out || num_frames <= 0) return 0;
    int done = 0;
    pthread_mutex_lock(&e->lock);
    while (done < num_frames) {
        render_block_locked(e);
        int chunk = num_frames - done;
        if (chunk > SM_FRAME_SIZE) chunk = SM_FRAME_SIZE;
        memcpy(interleaved_out + (size_t)done * 2, e->interleaved, (size_t)chunk * 2 * sizeof(float));
        done += chunk;
    }
    pthread_mutex_unlock(&e->lock);
    return done;
}
