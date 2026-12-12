# Berlin Meetups Event Calendar

This generates a single ICS file for all meetup.com groups that I am
subscribed to. I then subscribe to this ICS file using Thunderbird.

Groups are listed by urlname in `groups.txt`; events are fetched
anonymously from `api.meetup.com/gql2`, so no token is needed. Events up to `MEETUP_HORIZON_DAYS`
(default 60) days ahead are included.
API notes: https://github.com/captn3m0/meetup-re
