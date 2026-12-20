# Store and transport data

[Check storage](example:flash_space) before writing. File space is separate from RAM. This board has no SD slot. Release host storage ownership before local writes.

Try [JSON Lines](example:json_log) for recordings, [binary and Base64](example:packet_codec) for fixed-size fields, [regular expressions](example:regex_frame) for text frames and [arrays](example:numpy_samples) for statistics. Agree on byte order and scale first. Combine five light readings into an array, calculate a mean, save it under a new name and then publish the JSON.
