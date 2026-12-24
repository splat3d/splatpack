/* Lossless WebP through libwebp, with the settings 3dgsconverter uses (quality 100, method 1). */
#include <stdint.h>
#include <string.h>
#include <webp/encode.h>

typedef struct { uint8_t *out; size_t cap, len; } Sink;

static int sink_write(const uint8_t *data, size_t size, const WebPPicture *picture) {
    Sink *sink = picture->custom_ptr;
    if (size > sink->cap - sink->len) { return 0; }
    memcpy(sink->out + sink->len, data, size);
    sink->len += size;
    return 1;
}

/* Returns the number of bytes written to out, or 0 on failure. */
uint64_t pack_webp(const uint8_t *rgba, size_t rgba_len, uint32_t width, uint32_t height, uint8_t *out, size_t cap) {
    if (rgba_len != (size_t)width * height * 4) { return 0; }

    WebPConfig config;
    WebPPicture picture;
    if (!WebPConfigInit(&config) || !WebPPictureInit(&picture)) { return 0; }

    config.lossless = 1;
    config.quality = 100;
    config.method = 1;
    config.exact = 1; /* keep the colour of fully transparent splats */

    Sink sink = {out, cap, 0};
    picture.use_argb = 1;
    picture.width = (int)width;
    picture.height = (int)height;
    picture.writer = sink_write;
    picture.custom_ptr = &sink;

    int ok = WebPPictureImportRGBA(&picture, rgba, (int)width * 4) && WebPEncode(&config, &picture);
    WebPPictureFree(&picture);
    return ok ? sink.len : 0;
}
