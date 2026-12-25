# A 10,000-GPU Fleet on a Laptop: Stress-Testing DRA and Gang Scheduling With KWOK

## 00:00–02:00 · Audience vote

- A fleet has 5,000 free GPUs. Can it start eight workers that need eight GPUs each?
- Ask for a show of hands before revealing the layout.

## 02:00–05:00 · Twelve slots, two outcomes

- Draw two nodes with 8 + 4 free slots. Place three four-device workers.
- Redistribute the same slots as 6 + 6. Ask where the third worker goes.
- Add a group minimum of three. Predict how many Pods bind.

## 05:00–09:00 · Scale the example to 1,250 nodes

- Show how a ResourceSlice advertises devices and a ResourceClaim requests them.
- Compare packed, even and seeded random reservations in the allocator replay.
- Switch from four to five devices per worker, then to eight. Reveal the 625 versus zero result.

## 09:00–13:00 · Follow the scheduler decision

- Identify the real Kubernetes control plane and the workers simulated by KWOK.
- Replay the four placement cases with independent Pods and a PodGroup.
- Read the claim allocation failure and the minCount event side by side.

## 13:00–17:00 · Separate quota from available devices

- Show an eight-device Job waiting while another Job holds the queue quota.
- Release the reservation and follow the waiting Job by UID.
- Compare that with an eight-device request against a four-device limit. Raise the limit and follow the same Job again.

## 17:00–20:00 · Test which devices qualify

- Taint one of four devices. Compare requests with and without a device toleration.
- Split four devices across two fabric domains. Toggle the matching constraint, then place all four in one domain.

## 20:00–23:00 · Read the timing evidence

- Compare nine bursts across 10, 125 and 1,250 workers.
- Put the client’s last observed binding beside the scheduler’s mean successful attempt.
- Explain how polling, earlier reservations and simulated hardware limit the conclusions.

## 23:00–25:00 · Return to the vote and take questions

- Ask what information the audience would request before promising eight workers.
- Close with three checks. Does the queue admit the Job? Do eligible devices fit together? Can the whole group bind?
- Audience questions.
