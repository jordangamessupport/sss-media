#!/bin/sh
# add_music.sh VIDEO.mp4 MUSIC.wav OUT.mp4 [music_volume]
# Mixes a lo-fi bed under the game audio (music fades out at the end), loudness-normalised for TikTok (-14 LUFS).
V="$1"; M="$2"; O="$3"; VOL="${4:-0.5}"
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
ST=$(python3 -c "print(max(0, $D - 1.5))")
ffmpeg -v error -y -i "$V" -i "$M" -filter_complex "[1:a]volume=$VOL,afade=t=out:st=$ST:d=1.5[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$O"
