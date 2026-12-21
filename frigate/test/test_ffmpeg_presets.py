import unittest
from unittest.mock import patch

from frigate.config import FrigateConfig
from frigate.config.camera.ffmpeg import FFMPEG_INPUT_ARGS_DEFAULT
from frigate.const import CACHE_SEGMENT_FORMAT, FFMPEG_HVC1_ARGS, SUB_CACHE_TAG
from frigate.ffmpeg_presets import parse_preset_input, parse_preset_output_record


class TestFfmpegPresets(unittest.TestCase):
    def setUp(self):
        self.default_ffmpeg = {
            "mqtt": {"host": "mqtt"},
            "cameras": {
                "back": {
                    "ffmpeg": {
                        "inputs": [
                            {
                                "path": "rtsp://10.0.0.1:554/video",
                                "roles": ["detect"],
                            }
                        ],
                        "output_args": {
                            "detect": "-f rawvideo -pix_fmt yuv420p",
                            "record": "-f segment -segment_time 10 -segment_format mp4 -reset_timestamps 1 -strftime 1 -c copy -an",
                        },
                    },
                    "detect": {
                        "height": 1080,
                        "width": 1920,
                        "fps": 5,
                    },
                    "record": {
                        "enabled": True,
                    },
                    "name": "back",
                }
            },
        }

    def test_default_ffmpeg(self):
        FrigateConfig(**self.default_ffmpeg)

    def test_ffmpeg_hwaccel_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["hwaccel_args"] = (
            "preset-rpi-64-h264"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "preset-rpi-64-h264" not in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )
        assert "-c:v:1 h264_v4l2m2m" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_ffmpeg_hwaccel_apple_preset_decodes_every_stream(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["hwaccel_args"] = (
            "preset-apple-silicon-h265"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        cmd = " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        assert "-c:v hevc_v4l2m2m" in cmd
        assert "-c:v:1" not in cmd
        assert "scale=1920:1080" in cmd

    def test_ffmpeg_hwaccel_not_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["hwaccel_args"] = (
            "-other-hwaccel args"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "-other-hwaccel args" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_ffmpeg_hwaccel_scale_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["hwaccel_args"] = (
            "preset-nvidia-h264"
        )
        self.default_ffmpeg["cameras"]["back"]["detect"] = {
            "height": 1920,
            "width": 2560,
            "fps": 10,
        }
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "preset-nvidia-h264" not in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )
        assert "fps=10,scale_cuda=w=2560:h=1920,hwdownload,format=nv12" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_default_ffmpeg_input_arg_preset(self):
        frigate_config = FrigateConfig(**self.default_ffmpeg)

        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["input_args"] = (
            "preset-rtsp-generic"
        )
        frigate_preset_config = FrigateConfig(**self.default_ffmpeg)
        assert (
            # Ignore global and user_agent args in comparison
            frigate_preset_config.cameras["back"].ffmpeg_cmds[0]["cmd"]
            == frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"]
        )

    def test_ffmpeg_input_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["input_args"] = (
            "preset-rtmp-generic"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "preset-rtmp-generic" not in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )
        assert (" ".join(parse_preset_input("preset-rtmp-generic", 5))) in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_ffmpeg_input_args_as_string(self):
        # Strip user_agent args here to avoid handling quoting issues
        defaultArgsList = parse_preset_input(FFMPEG_INPUT_ARGS_DEFAULT, 5)[2::]
        argsString = " ".join(defaultArgsList) + ' -some "arg with space"'
        argsList = defaultArgsList + ["-some", "arg with space"]
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["input_args"] = argsString
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert set(argsList).issubset(
            frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"]
        )

    def test_ffmpeg_input_not_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["input_args"] = "-some inputs"
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "-some inputs" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_ffmpeg_output_record_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["output_args"]["record"] = (
            "preset-record-generic-audio-aac"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "preset-record-generic-audio-aac" not in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )
        assert "-c:v copy -c:a aac" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )

    def test_ffmpeg_output_record_not_preset(self):
        self.default_ffmpeg["cameras"]["back"]["ffmpeg"]["output_args"]["record"] = (
            "-some output -segment_time 10"
        )
        frigate_config = FrigateConfig(**self.default_ffmpeg)
        assert "-some output" in (
            " ".join(frigate_config.cameras["back"].ffmpeg_cmds[0]["cmd"])
        )


AUDIO_RECORD_PRESETS = [
    "preset-record-generic-audio-aac",
    "preset-record-generic-audio-copy",
    "preset-record-ubiquiti",
]
SILENT_RECORD_PRESETS = [
    "preset-record-generic",
    "preset-record-mjpeg",
    "preset-record-jpeg",
]
MAIN_OUTPUT = f"back@{CACHE_SEGMENT_FORMAT}"
SUB_OUTPUT = f"back{SUB_CACHE_TAG}@"


def stream_maps(args: list[str]) -> list[str]:
    """Return the value of every -map flag in args, in order."""
    return [args[i + 1] for i, part in enumerate(args) if part == "-map"]


def record_cmd(config: FrigateConfig, camera: str, output_tag: str) -> list[str]:
    """Return the ffmpeg cmd whose output path contains output_tag."""
    for ffmpeg_cmd in config.cameras[camera].ffmpeg_cmds:
        if any(output_tag in part for part in ffmpeg_cmd["cmd"]):
            return ffmpeg_cmd["cmd"]
    raise AssertionError(f"no ffmpeg cmd writes {output_tag}")


def record_output_args(cmd: list[str], output_tag: str) -> list[str]:
    """Return the output args that precede the record output path in cmd."""
    camera_input = len(cmd) - 1 - cmd[::-1].index("-i")
    output_path = next(i for i, part in enumerate(cmd) if output_tag in part)
    return cmd[camera_input + 2 : output_path]


class TestRecordPresetStreamMaps(unittest.TestCase):
    def setUp(self):
        self.config = {
            "mqtt": {"host": "mqtt"},
            "cameras": {
                "back": {
                    "ffmpeg": {
                        "inputs": [
                            {
                                "path": "rtsp://10.0.0.1:554/video",
                                "roles": ["record"],
                            },
                            {
                                "path": "rtsp://10.0.0.1:554/sub",
                                "roles": ["detect", "record_sub"],
                            },
                        ],
                        "output_args": {
                            "record": "preset-record-generic-audio-aac",
                        },
                    },
                    "detect": {"height": 720, "width": 1280, "fps": 5},
                    "record": {"enabled": True, "sub": {"enabled": True}},
                }
            },
        }

    def test_every_record_preset_maps_first_non_cover_video_stream_of_camera(self):
        for preset in AUDIO_RECORD_PRESETS + SILENT_RECORD_PRESETS:
            with self.subTest(preset=preset):
                args = parse_preset_output_record(preset, False)
                assert stream_maps(args)[0] == "0:V:0"

    def test_audio_presets_map_at_most_one_optional_audio_stream(self):
        for preset in AUDIO_RECORD_PRESETS:
            with self.subTest(preset=preset):
                args = parse_preset_output_record(preset, False)
                assert stream_maps(args) == ["0:V:0", "0:a:0?"]
                assert "-an" not in args

    def test_silent_presets_map_video_only_and_drop_audio(self):
        for preset in SILENT_RECORD_PRESETS:
            with self.subTest(preset=preset):
                args = parse_preset_output_record(preset, False)
                assert stream_maps(args) == ["0:V:0"]
                assert "-an" in args

    def test_apple_compatibility_appends_hvc1_tag_after_mapped_preset(self):
        args = parse_preset_output_record("preset-record-generic-audio-aac", True)
        assert args[-len(FFMPEG_HVC1_ARGS) :] == FFMPEG_HVC1_ARGS
        assert stream_maps(args) == ["0:V:0", "0:a:0?"]

    def test_map_streams_false_returns_the_preset_without_maps(self):
        for preset in AUDIO_RECORD_PRESETS + SILENT_RECORD_PRESETS:
            with self.subTest(preset=preset):
                mapped = parse_preset_output_record(preset, False)
                unmapped = parse_preset_output_record(preset, False, map_streams=False)
                assert "-map" not in unmapped
                assert mapped[len(mapped) - len(unmapped) :] == unmapped

    def test_record_and_record_sub_commands_map_camera_streams(self):
        config = FrigateConfig(**self.config)
        for tag in (MAIN_OUTPUT, SUB_OUTPUT):
            with self.subTest(output=tag):
                cmd = record_cmd(config, "back", tag)
                args = record_output_args(cmd, tag)
                assert stream_maps(args) == ["0:V:0", "0:a:0?"]

    def test_detect_output_is_not_mapped(self):
        config = FrigateConfig(**self.config)
        cmd = record_cmd(config, "back", SUB_OUTPUT)
        sub_output = next(i for i, part in enumerate(cmd) if SUB_OUTPUT in part)
        assert "pipe:" in cmd[sub_output + 1 :]
        assert "-map" not in cmd[sub_output + 1 :]

    def test_extra_input_in_input_args_leaves_stream_choice_to_ffmpeg(self):
        for camera_input in self.config["cameras"]["back"]["ffmpeg"]["inputs"]:
            camera_input["input_args"] = (
                "-f lavfi -i anullsrc=channel_layout=mono:sample_rate=8000 "
                "-rtsp_transport tcp"
            )
        config = FrigateConfig(**self.config)
        for tag in (MAIN_OUTPUT, SUB_OUTPUT):
            with self.subTest(output=tag):
                cmd = record_cmd(config, "back", tag)
                assert "-map" not in cmd
                assert "-c:a aac" in " ".join(cmd)

    def test_input_preset_that_expands_to_an_extra_input_leaves_stream_choice_to_ffmpeg(
        self,
    ):
        for camera_input in self.config["cameras"]["back"]["ffmpeg"]["inputs"]:
            camera_input["input_args"] = "preset-test-extra-input"
        extra_input = ["-f", "lavfi", "-i", "anullsrc", "-rtsp_transport", "tcp"]
        with patch.dict(
            "frigate.ffmpeg_presets.PRESETS_INPUT",
            {"preset-test-extra-input": extra_input},
        ):
            config = FrigateConfig(**self.config)
            for tag in (MAIN_OUTPUT, SUB_OUTPUT):
                with self.subTest(output=tag):
                    cmd = record_cmd(config, "back", tag)
                    assert "anullsrc" in cmd
                    assert "-map" not in cmd

    def test_hwaccel_preset_with_an_extra_input_counts_only_where_it_is_used(self):
        self.config["cameras"]["back"]["ffmpeg"]["hwaccel_args"] = (
            "preset-test-extra-input"
        )
        with patch.dict(
            "frigate.ffmpeg_presets.PRESETS_HW_ACCEL_DECODE",
            {"preset-test-extra-input": "-f lavfi -i anullsrc"},
        ):
            config = FrigateConfig(**self.config)
            main_cmd = record_cmd(config, "back", MAIN_OUTPUT)
            sub_cmd = record_cmd(config, "back", SUB_OUTPUT)
        # hwaccel args only reach the detect input, here the record_sub one
        assert "anullsrc" not in main_cmd
        assert stream_maps(main_cmd) == ["0:V:0", "0:a:0?"]
        assert "anullsrc" in sub_cmd
        assert "-map" not in sub_cmd

    def test_custom_record_args_keep_user_maps_with_extra_input(self):
        ffmpeg = self.config["cameras"]["back"]["ffmpeg"]
        ffmpeg["output_args"]["record"] = (
            "-f segment -segment_time 10 -segment_format mp4 -reset_timestamps 1 "
            "-strftime 1 -map 0:v -map 1:a -c:v copy -c:a aac"
        )
        ffmpeg["inputs"][0]["input_args"] = "-f lavfi -i anullsrc -rtsp_transport tcp"
        config = FrigateConfig(**self.config)
        cmd = record_cmd(config, "back", MAIN_OUTPUT)
        assert stream_maps(record_output_args(cmd, MAIN_OUTPUT)) == ["0:v", "1:a"]


if __name__ == "__main__":
    unittest.main(verbosity=2)
