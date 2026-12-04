"""Render the MQ timestamp reply from one typed clock sample."""
from indexed_listing import templates
from oracle import QUEUE_RECORD_SIZE


def system_date_job(case, scenarios):
    date, time = case["timestamp"].split()
    sample = dict(localDate=int(date.replace("-", "")), localTime=int(time.replace(":", "")))
    response = scenarios.run("inquireSystemClock", systemClockSample=sample,
                             systemClockReply={})["systemClockReply"]["clock"]
    date_digits = f"{response['localDate']:08}"
    time_digits = f"{response['localTime']:06}"
    display_date = f"{date_digits[4:6]}-{date_digits[6:]}-{date_digits[:4]}"
    display_time = f"{time_digits[:2]}:{time_digits[2:4]}:{time_digits[4:]}"
    reply = templates()["systemDateReply"].format(date=display_date, time=display_time)
    return dict(exit=0, abend=None, systemDateReply=reply.ljust(QUEUE_RECORD_SIZE).encode("ascii"))
