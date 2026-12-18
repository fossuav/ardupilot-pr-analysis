# Log 35's DVR video against the log (2026-12-18)

The goggles' recording of log 35 (`STAT_BOOTCNT` 114) is not kept here (538 MB);
Andy has it. ffmpeg came from the `imageio_ffmpeg` package
(`python3 -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"`),
which lacks `drawtext`.

    video_stats.py FFMPEG VIDEO stats.csv 10     luma, contrast, frame difference, detail
    video_snow.py FFMPEG VIDEO snow.csv 10       chroma high-frequency energy and saturation
    breakup_vs_log.py snow.csv LOG.bin 4.9 T0 T1 breakup per log second against distance,
                                                 height, attitude, battery and mode

Sync: video time = log time + 4.9 s, from the OSD's mode changing LOIT to GUID
between video 147.1 and 147.2 s (`-ss` before `-i`, 0.1 s steps, the mode cell
cropped) against the log's MODE at 142.27 s. A contact sheet sampled every 5 s
gave 2.7 s, which was wrong.
