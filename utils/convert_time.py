def convert_time_format(time_str):
    # input: 00:00:10:12
    h, m, s, ms = time_str.split(":")

    ms = int(ms) * 10  # approx conversion

    return f"{h}:{m}:{s},{ms:03}"