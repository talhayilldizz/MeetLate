import sounddevice as sd


class AudioDevices:

    @staticmethod
    def list_devices():

        devices = sd.query_devices()
        host_apis = sd.query_hostapis()

        result = []

        for index, device in enumerate(devices):

            result.append({
                "id": index,
                "name": device["name"],
                "host_api": host_apis[
                    device["hostapi"]
                ]["name"],
                "input_channels": device["max_input_channels"],
                "output_channels": device["max_output_channels"],
                "sample_rate": device["default_samplerate"]
            })

        return result

    @staticmethod
    def get_default_devices():

        return {
            "input": sd.default.device[0],
            "output": sd.default.device[1]
        }

    @staticmethod
    def get_format(
        device_id: int | None,
        kind: str
    ) -> dict:

        if kind not in ("input", "output"):
            raise ValueError("Invalid device type")

        if device_id is None:

            default_devices = (
                AudioDevices.get_default_devices()
            )

            device_id = default_devices[kind]

        devices = sd.query_devices()

        if not 0 <= device_id < len(devices):
            raise ValueError(
                f"Audio device not found: {device_id}"
            )

        device = devices[device_id]

        max_channels = device[
            f"max_{kind}_channels"
        ]

        if max_channels == 0:
            raise ValueError(
                f"Device does not support {kind}: "
                f"{device['name']}"
            )

        channel_options = (
            [2, 1]
            if max_channels >= 2
            else [1]
        )

        sample_rates = list(dict.fromkeys([
            int(device["default_samplerate"]),
            48000,
            44100,
            16000
        ]))

        checker = (
            sd.check_input_settings
            if kind == "input"
            else sd.check_output_settings
        )

        for sample_rate in sample_rates:

            for channels in channel_options:

                try:

                    checker(
                        device=device_id,
                        channels=channels,
                        dtype="int16",
                        samplerate=sample_rate
                    )

                    return {
                        "device_id": device_id,
                        "name": device["name"],
                        "sample_rate": sample_rate,
                        "channels": channels
                    }

                except (sd.PortAudioError, ValueError):
                    continue

        raise RuntimeError(
            f"No supported audio format found: "
            f"{device['name']}"
        )


if __name__ == "__main__":

    for device in AudioDevices.list_devices():

        print(device)

    print("\nDefault devices:")

    print(AudioDevices.get_default_devices())