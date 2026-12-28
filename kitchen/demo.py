"""A vault for a made-up person, with dates around today, to try Kitchen Table without your own notes (compose.demo.yaml)."""
import datetime as dt

from . import config, vault


def fill():
    if vault.exists():
        return
    vault.create()
    d = lambda n: str(config.today() + dt.timedelta(days=n))  # noqa: E731
    w = vault.write
    w("context/about-me.md", "# About me\n\n- Name: Robin\n- What I do: runs a small bike repair shop, two days a week from home\n- Pets: Biscuit, a beagle\n- What I want more of: evenings off, time outdoors\n")
    w("context/how-i-work.md", "# How I work\n\n- Best hours for focused work: before noon\n- How I like answers: short, direct, the main point first\n")
    w("os/priorities.md", f"# Priorities\n\n## This week\n- [/] Finish the spring service price list (due {d(1)})\n- [ ] Book Biscuit's vet check\n- [x] Order brake pads\n\n## This quarter\n1. Make bookings online instead of by phone\n2. Two evenings off every week\n\n## Not now\n- A second location\n")
    w("os/projects/online-booking.md", f"# Online booking\n\n- Status: active\n- Goal: customers book a repair without calling\n- Why it matters: fewer interruptions in the workshop\n- Target date: {d(30)}\n\n## Next actions\n- [x] List what a booking must ask\n- [/] Compare three booking tools\n- [ ] Ask two regular customers what they think (due {d(3)})\n- [ ] Write the text for the booking page\n\n## Notes\nThe tool must send a reminder the day before. See [the choice](../../knowledge/decisions/booking-tool.md).\n")
    w("os/projects/garden-shed.md", f"# Garden shed\n\n- Status: active\n- Goal: a dry place for tools before the rain\n- Why it matters:\n- Target date:\n\n## Next actions\n- [ ] Measure the back wall (due {d(-2)})\n- [ ] Get a quote for the roof\n\n## Notes\n")
    w("os/projects/learn-italian.md", "# Learn Italian\n\n- Status: idea\n- Goal: order dinner in Rome without pointing\n- Why it matters:\n- Target date:\n\n## Next actions\n- [ ] Try one evening class\n\n## Notes\n")
    w("knowledge/decisions/booking-tool.md", f"# Decision: which booking tool\n\n- Date: {d(-6)}\n- Status: proposed\n\n## What forced this decision\nTwelve calls on one Saturday.\n\n## Options\n1. A plugin on the website\n2. A separate booking service\n\n## What I chose, and why\nLeaning to the separate service: it sends reminders by itself.\n")
    w("knowledge/winter-bike-storage.md", "# Winter bike storage\n\nClean and dry the chain first, then oil it lightly. Hang the bike or move the tyres every few weeks. Keep batteries indoors at about half charge.\n")
    for n, done, note in ((-1, "Serviced four bikes", "A customer asked for a pick-up service. Third time this month."), (-2, "Sent the invoice to the school", "Biscuit is limping a little.")):
        day = config.today() + dt.timedelta(days=n)
        w(vault.log_name(day), f"# {day}\n\n## Done\n- {done}\n\n## Decisions\n-\n\n## Notes / ideas\n- {note}\n\n## Next\n-\n")
