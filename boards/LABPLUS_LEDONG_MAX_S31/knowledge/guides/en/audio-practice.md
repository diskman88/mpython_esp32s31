# From tones to speech

Start quietly with the [tone](example:audio_tone). With consent, compare [input levels](example:audio_level) or try [PCM loopback](example:audio_pcm). At 16 kHz, two 16-bit channels use 64,000 bytes per second.

## Choose a path

[Record a file](example:audio_wav) under a new name, [play locally](example:audio_file), use [pause and resume](example:audio_buttons) or [stream from the LAN](example:audio_stream). [Speech synthesis](example:tts) and [command recognition](example:sr) require their own model files.

Stop each service before starting another. Use `stop()` then `player_deinit()` for files, `recorder_deinit()` for recording and `deinit()` for direct PCM. Player states 1 through 5 mean playing, paused, stopped, finished and error. Check file paths and available space first.
