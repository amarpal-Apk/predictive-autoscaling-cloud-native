# Recorded hosted Kind results — not live

Use this page as the opening screen for the recorded portion of the faculty presentation. Keep the same label visible while showing the archived material. Stage the files from the checkout before the session so the excerpt can run without GitHub or an active cluster.

| Faculty slide 13 timing | Show and explain |
| --- | --- |
| 11:20–11:45 | Show the label and the archived browser evidence. Point out forecast target time and the dashboard's replica and readiness states. [Step 22 archived receipts](../../experiments/rehearsals/20261213T104730Z-step22/) |
| 11:45–12:45 | Walk through the hosted Step 22 Ready sequence of 1→2→1. The scale-up followed the current-rate guard and the forecast contributed to scale-down. The hosted run completed 14,149 requests with zero HTTP failures or dropped iterations. [Guided rehearsal results](../15_MINUTE_DEMO.md#hosted-step-22-rehearsal-evidence) |
| 12:45–13:35 | Show the matched study resource plot separately. State the 23% configured replica-second reduction versus HPA, higher measured CPU on dynamic workloads, and that advance predictive scale-up remains unproven. [Archived plot](../../experiments/evaluation/20261212T094046Z-48958992647/resources.png) · [Evidence map](EVIDENCE_TO_CLAIM.md) |

Keep the longer hosted soak available for questions. It recorded 61,649 requests, zero failures or drops, and Ready replicas 1→2→1→2→1→2→1. The added pods took 58–61 seconds to become Ready. [Soak review](../../experiments/audits/20261213T074404Z-step21/stability/review.json) · [Rate series](../../experiments/audits/20261213T074404Z-step21/stability/rates.csv)
