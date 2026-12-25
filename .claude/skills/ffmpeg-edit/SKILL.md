---
name: ffmpeg-edit
description: ffmpeg commands for cutting, vertical (TikTok) conversion, burning subtitles and exporting video. Use when a video file must be cut, resized or exported.
---

ffmpeg must be installed (`winget install Gyan.FFmpeg` on Windows). Check with `ffmpeg -version`.
Always write to a new output file; never overwrite the source.

Probe a file:
```
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate -of default=nw=1 in.mp4
```

Cut a segment (re-encode, accurate):
```
ffmpeg -i in.mp4 -ss 00:00:10 -to 00:00:25 -c:v libx264 -c:a aac out.mp4
```

Join clips (list.txt lines: `file 'a.mp4'`):
```
ffmpeg -f concat -safe 0 -i list.txt -c copy out.mp4
```

16:9 to 9:16 (center crop, TikTok):
```
ffmpeg -i in.mp4 -vf "crop=ih*9/16:ih,scale=1080:1920" -c:v libx264 -c:a aac tiktok.mp4
```

Burn subtitles from .srt:
```
ffmpeg -i in.mp4 -vf "subtitles=subs.srt" -c:a copy out.mp4
```

YouTube export (1080p): `-vf scale=1920:1080 -c:v libx264 -crf 18 -preset slow -c:a aac -b:a 192k`

Remove silence: use the `silencedetect` filter to find gaps, then build a cut list; do not guess times.
