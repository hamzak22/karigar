# Usability check (NFR-USE-2)

**Pass mark:** 90% of people post a job in under 2 minutes, and 90% send a bid in under 1 minute.

With 5 to 9 people, 90% means **everyone** must make the time. With 10 to 19, one person may miss it.
If you can, test 10 people for each task.

## Who to ask

- At least 5 people for each task, who have never used Karigar. Not classmates who helped build it.
- **Customer task:** adults who might hire a worker.
- **Worker task:** real workers if possible, such as an electrician or a plumber. Testing at least 3
  here also covers the Roman Urdu review.
- Use a phone, ideally their own. Allow 15 minutes each.

## Before the first person

1. Use the deployed site, or your laptop with the phone on the same Wi-Fi (see the end of this page).
2. Open the site a minute before each person starts, so the server is awake.
3. Prepare one **customer account** and one **worker account** with the trade Plumber, both in
   Islamabad. Sign in for the person: registering is not part of the timed tasks.
4. From a second customer account, post one plumbing job in Islamabad for each worker. Each person can
   bid only once on a job, so use a new worker account, or a new job, for each person.
5. Do one practice run with a teammate. Do not count it.

## What to say

> Thank you for helping. We are testing the app, not you, so nothing you do is wrong. Please say what
> you are thinking. I can't help while you do the task, but I'll answer everything afterwards. I will
> note your time, not your name. You can stop whenever you like. Is that all right?

Wait for a yes. Ask separately before taking any photo or recording.

## Task 1: post a job (target: under 2 minutes)

Start on the **My jobs** screen. Say:

> Your kitchen tap leaks and you want a plumber. You live in F-7, Islamabad. Use this app to ask for
> one.

- **Start the clock** when you finish the last sentence.
- **Stop the clock** when the new job's page opens.

## Task 2: send a bid (target: under 1 minute)

Start on the **Find work** screen, with the job at the top. Say:

> You are a plumber. Someone's kitchen tap is leaking. Offer to do the whole job for 1,500 rupees, and
> say you can come in one hour.

In Roman Urdu:

> Aap plumber hain. Kisi ka nalka leak ho raha hai. Poore kaam ke 1,500 rupay batayein, aur batayein
> ke aap ek ghantay mein aa sakte hain.

- **Start the clock** when you finish the last sentence.
- **Stop the clock** when "Bid sent" appears.

## While they work

- Stay quiet. If they ask for help, say "What would you try?"
- Write down where they stop, go back or tap the wrong thing, in their own words.
- Count it as **not finished** if they give up, need your help, or take more than 5 minutes.

## Afterwards, ask

1. What was the hardest part?
2. Was any word unclear?
3. Workers only: read five labels aloud from the screen. Does each one sound right? What would you say
   instead?
4. How easy was it, from 1 (very hard) to 5 (very easy)?

## Results

Use numbers, not names. Time in minutes and seconds, such as 1:25.

### Task 1: post a job

| Person | Date | Phone | Time | Finished without help | Under 2:00 | Ease 1–5 | What got in the way |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | | | | | | | |
| C2 | | | | | | | |
| C3 | | | | | | | |
| C4 | | | | | | | |
| C5 | | | | | | | |

**Result:** ___ of ___ under 2 minutes = ___%. Target 90%: met / not met.

### Task 2: send a bid

| Person | Date | Phone | Time | Finished without help | Under 1:00 | Ease 1–5 | What got in the way |
| --- | --- | --- | --- | --- | --- | --- | --- |
| W1 | | | | | | | |
| W2 | | | | | | | |
| W3 | | | | | | | |
| W4 | | | | | | | |
| W5 | | | | | | | |

**Result:** ___ of ___ under 1 minute = ___%. Target 90%: met / not met.

Someone who did not finish counts as missing the target. Never leave them out.

### Words that sounded wrong

| Label on screen | What the worker would say | How many said so |
| --- | --- | --- |
| | | |

## What to do with the results

1. List the problems by how many people hit them. Fix anything that stopped two or more people.
2. Correct wording in `frontend/src/i18n/labels.ts`.
3. If a target was missed, fix the cause and test again with **new** people.
4. Copy both result lines into [test-report.md](test-report.md), even if a target was missed.

## Using a phone with your laptop

Only needed before the site is deployed. Start the API as usual, then in `frontend/`:

```bash
npm run dev -- --host
```

Open the "Network" address it prints on a phone on the same Wi-Fi. If it does not load, allow Node.js
through Windows Firewall for private networks. The app gives the phone the same data as your laptop.
