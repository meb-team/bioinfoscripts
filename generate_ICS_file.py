#!/usr/bin/env python3
""" This script aims to generate ICS file from a list of dates
Note, like primarly all events are planned from 8:00 to 12:00, the accepted
format is a list of dates in the format YYYY-MM-DD
"""

from argparse import RawTextHelpFormatter
from datetime import datetime, timedelta
from base64 import b64encode
from uuid import uuid4

import sys
import argparse
import icalendar as ic
import numpy as np


def _validate_date(date_text, dateformat="%Y-%m-%d"):
    """Validate format of date"""
    try:
        datetime.strptime(date_text, dateformat)
    except ValueError as e:
        raise ValueError("Incorrect date format, should be YYYY-MM-DD, "
                         f"got value {date_text}\n") from e
    return True


def _validate_time(date_text, timeformat="%H:%M"):
    """Validate format of time"""
    try:
        datetime.strptime(date_text, timeformat)
    except ValueError as e:
        raise ValueError("Incorrect date format, should be HH:MM, got value"
                         f"{date_text}\n") from e
    return True


def _check_input(infile):
    """Verify that input file is CSV, has the right number of fields, date and
     time have the right format. Reminder format is tested later.
    """
    with open(infile, "r", encoding="utf-8") as fi:
        for line in fi.readlines():
            l = line.rstrip().split(",")
            # Is CSV well formated?
            if len(l) != 6:
                raise AttributeError(f"Input file '{infile}' has {str(len(l))}"
                                     " columns while 6 are required.\n Please"
                                     " make sure the file has the 6 fields "
                                     "presented in the documentation\n")

            # Check dates
            _validate_date(l[0])
            _validate_time(l[1])
            _validate_time(l[2])

    return True


def uuidgen(count, _randint=np.random.randint):
    """Generate a unique UUID for each event
    Usage : list(uuidgen(1))[0].decode('ascii') to get a single UUID as string
    """
    generated = set()

    while True:
        if len(generated) == count:
            return

        candidate = b64encode(uuid4().hex.encode()).upper()[:_randint(12, 20)]
        if candidate not in generated:
            generated.add(candidate)
            yield candidate


def parse_lines_as_events(infile):
    """Read the file and store all values in a dict for each event.
    Key is an unique identifier
    """
    fields = ["start", "end", "name", "place", "reminder"]
    all_events = {}

    # loop over the lines of line (dates)
    with open(infile, "r", encoding="utf-8") as fi:
        for line in fi.readlines():
            l = line.rstrip().split(',')

            # Init the dict, key is UUID, values are all fields except "date"
            uuid = list(uuidgen(1))[0].decode('ascii')
            all_events[uuid] = {key: "" for key in fields[1:]}

            all_events[uuid]["start"] = datetime.strptime(l[0] + '-' + l[1],
                                                          "%Y-%m-%d-%H:%M")
            all_events[uuid]["end"] = datetime.strptime(l[0] + '-' + l[2],
                                                        "%Y-%m-%d-%H:%M")
            all_events[uuid]["name"] = l[3]
            all_events[uuid]["place"] = l[4]

            # Reminder
            if l[5] == "":
                all_events[uuid]["reminder"] = 'no'
            else:
                try:
                    datetime.strptime(l[5], "%M")
                    all_events[uuid]["reminder"] = int(l[5])
                except ValueError:
                    print("Reminder has not the appropriate value, expected 0 "
                          f"to 59. Current value is '{l[5]}'. Set to default"
                          "15 mn\n")
                all_events[uuid]["reminder"] = 15

    return all_events


def create_events(cal, events):
    """Create all events from the input dict"""

    # Add mandatory fields to be compliant with the RFC 5545 3.6
    cal.add('prodid', 'New events')
    cal.add('version', '2.0')

    for uuid, evt in events.items():
        # create the event
        new_event = ic.Event()
        new_event.add('uid', uuid)
        new_event.add('summary', evt["name"])
        new_event.add('dtstart', evt["start"])
        new_event.add('dtend', evt["end"])
        new_event.add('location', evt["place"])
        new_event.add('dtstamp', datetime.today())

        # Create the reminder if needed
        if evt['reminder'] != 'no':
            alarm_before = ic.Alarm()
            alarm_before.add("action", "DISPLAY")
            alarm_before.add("trigger", timedelta(minutes=-evt["reminder"]))
            alarm_before.add("description", f"Reminder: '{evt['name']}' in "
                             f"{str(evt['reminder'])} minutes")
            new_event.add_component(alarm_before)

        # Add the event in the calendar
        cal.add_component(new_event)
    return cal


def print_cal(cal, outfile):
    """Print the calendar in a file"""

    with open(outfile, 'wb') as f:
        f.write(cal.to_ical())
    return True


if __name__ == "__main__":
    __description__ = "This is a very basic program that generates ICal file" \
                      " for a list of events in a CSV file. Columns are:\n" \
                      "\tDate (YYYY-MM-DD), start (HH:MM), end (HH:MM), name" \
                        ", place, reminder (MM, 0 to 59 mn)\n" \
                      "If the reminder is left blank, no reminder."
    parser = argparse.ArgumentParser(formatter_class=RawTextHelpFormatter,
                                     description=__description__)
    parser.add_argument('events', help='CSV File (see description) with all '
                        "events")
    parser.add_argument('outfile', help='Basename of the calendar file')

    args = parser.parse_args()

    if len(sys.argv) == 1:
        # In the case where nothing is provided
        parser.print_usage(file=sys.stderr)
        sys.exit(1)

    try:
        # Add checks if input and output file exists ==> raise error

        # sanity check
        _check_input(args.events)

        # Init the calendar
        cal = ic.Calendar()

        # Parse the file
        parsed_events = parse_lines_as_events(args.events)

        # Create the events
        cal = create_events(cal, parsed_events)

        # Write the ICS file
        print_cal(cal, args.outfile + ".ics")
        print(f"All events are available in the file: {args.outfile}.ics")


    except Exception as e:
        # Something went wrong with the arguments?!
        print(e)
        sys.exit(1)
