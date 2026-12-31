# 0 of 23 official MCP write tools accept an idempotency key: a probe, a model checker, and what I got wrong

*Ruben John Mendoza, 31 December 2026*

Two agents edit the same file. The file says `one two`. Agent A asks for `one` to become `uno`. Agent B asks for `two` to become `dos`. Each agent has started its own copy of the official MCP filesystem server, which is what happens when two desktop clients point at the same folder.

I ran that race 10 times. In 3 of the 10, both calls to `edit_file` came back as successes, each with a tidy diff against the original text, and one of the two edits was gone. In 6, the server noticed that the file had changed, refused one call and said so. In 1, the calls landed one after the other and both edits survived. When both calls went through a single server process, none of the 10 races went wrong.

```mermaid
sequenceDiagram
  participant A as Agent A
  participant S1 as Server process 1
  participant F as a.txt
  participant S2 as Server process 2
  participant B as Agent B
  A->>S1: edit one to uno
  B->>S2: edit two to dos
  S1->>F: read "one two"
  S2->>F: read "one two"
  S1->>F: write "uno two"
  S2->>F: write "one dos"
  S1-->>A: success, with a diff
  S2-->>B: success, with a diff
  Note over F: "uno" is gone, and nobody was told
```

*One way to lose the edit. The probe recorded the answers and the final file, not the order of the reads and writes, so the interleaving is my reading of the result.*

`git_merge` had a stranger failure. In 7 of 10 races between two server processes, one merge worked and the other reported that it had been aborted "and the repository is unchanged". It wasn't. The losing merge had left its file in the folder and in the index, and the file from the merge that *worked* was missing from the index, which Git reads as a staged deletion. The leftover state is Git's own behaviour: plain `git merge` leaves the same when its last step, moving the branch, fails. The false reassurance is the server's. An agent that believes it and commits next would record the wrong thing.

I'm not the first to see the lost edit. It was reported upstream as [#5856](https://github.com/modelcontextprotocol/servers/issues/5856) before I ran anything, and the maintainers documented what remains of it in [#5920](https://github.com/modelcontextprotocol/servers/pull/5920). My probe reproduced it on the version I had pinned. For `git_merge`, the nearest upstream thread is [#5755](https://github.com/modelcontextprotocol/servers/issues/5755), which covers a related case and not this symptom. The [upstream status](#prior-art-and-upstream-status) has the details.

Neither failure needs a bad model or a malicious prompt. They sit below the agent, in the gap between what a tool reports and what it did. This essay is about measuring that gap, checking plans against the measurements, and the places where my own work was wrong. It's long because the caveats matter as much as the numbers.

One disclosure first. I directed this work, set the limits and approved each phase. Claude Code wrote most of the code, the specification and the scenarios. No outside person has reviewed any of it. All workflows, orders and customers are invented.

## What I measured, and how

The question was narrow: what does each write tool do when a call is repeated, loses its answer, collides with another call, or is undone? And does that match what the tool declares about itself?

I took the 23 write tools of 4 official MCP servers: filesystem (8 tools), memory (6), git (6) and SQLite (3, in a server the MCP project has since archived). To test the probe itself, I wrote 2 mock servers with 13 behaviour profiles whose true contracts I knew. One forgets keys after a restart. One commits late. One declares itself idempotent and duplicates anyway. The final run has 2,218 trials: 1,186 on the official tools and 1,032 on the mocks.

Four decisions shaped the method:

1. **The method was committed before the data.** The [method file](https://github.com/rubenjohnmendoza-dev/exogenous-mcp/blob/eecd014/docs/probe-method.md) went in at `954e0d1`, before any tool was called. I had already read the servers' source, so I knew the annotations. I didn't know the results.
2. **The oracle never asks the server.** State is read from the files, the memory file, `git` commands or the database file. A server that misreports its own work can't hide it. The one exception is `append_insight`, whose notes exist only inside the server process.
3. **Faults are injected in the transport.** A real client talks to a real server over stdio, and a layer between them can drop an answer or deliver a message twice. The tool doesn't know it is being tested.
4. **Code derives the contract.** Fixed rules turn the trials into fields such as "has a lookup that notices the effect". No person and no language model sets them. Each trial ran 3 times and each race 10 times.

I didn't let annotations count as evidence. MCP tools can declare `idempotentHint` and `destructiveHint`, and the SDK's own type documentation calls them hints that aren't guaranteed to be faithful. So I recorded them, compared them, and never let a hint make a plan less careful. That turned out to be the right rule for a reason I hadn't expected.

## What the tools did

<!-- table:totals -->

| Official write tools that... | Count |
| --- | --- |
| accept an idempotency key | **0 of 23** |
| have a lookup that notices the effect | 22 of 23 |
| can be undone exactly, in every case tried | 18 of 23 |
| have an extra effect when a call is repeated at once | 4 of 23 |
| change the state when a repeat arrives late | **23 of 23** |
| answer a retry with an error although the first call worked, in at least one case | 7 of 23 |
| gave a wrong result in a race inside one server process | 0 of 23 |
| gave a wrong result in a race between two processes (`append_insight` can't be tested) | 2 of 23 |

<!-- /table:totals -->

**No tool accepts an idempotency key.** I counted any parameter whose name looked like one. The caller has no way to say "this is the same request as before".

This isn't only a habit of four servers. In a separate [census](https://github.com/rubenjohnmendoza-dev/chronicle/blob/2b7911c/README.md#census) I read the source of a random sample of open-source MCP repositories, and 14 of 680 write tools (2.1%, 95% interval 0.7–3.8%) accepted a key. That figure comes from rules and AI labelling, not from calling the tools, so it is weaker evidence about more tools.

**The 23 of 23 needs care.** In that trial, a call works, somebody else changes the same thing, and then an old copy of the call arrives. `delete_file` deletes the new file that a colleague has just put at that path. `git_commit` commits what somebody else staged.

I built each case to expose this. For `edit_file` I left the old text in place, so its own check for matching text would pass. Repeat almost any state-changing operation after the state has moved, and it will act again. A tool that didn't would need a memory of earlier calls, or a precondition that notices the change. So read 23 of 23 as "none of these tools has a built-in defence against this", and not as a rate. It says nothing about how often a repeat arrives late in practice.

**An error on a retry often means success.** For 7 of 23 tools, the first call worked, its answer was lost, and the retry came back as an error, such as "destination already exists". An agent that reads the error as failure draws the wrong conclusion, and may go looking for another way to do what is already done.

**Lookup is the way out.** 22 of 23 tools have a sibling read tool that notices the effect. Recovery is usually possible, but the caller has to do it.

### Declared against observed

I expected to find annotations that lie. Mostly I didn't.

All 14 official tools that declare `idempotentHint: true` behaved that way when the repeat came at once. All 14 also changed the state when the repeat came late. The hint is accurate and answers a different question from the one an agent has after a timeout. These are the mismatches on official tools:

<!-- table:mismatches -->

| Tool | Declares | What it did |
| --- | --- | --- |
| `move_file`, `git_commit`, `git_create_branch`, `git_checkout` | `idempotentHint: false` | No repeat had an extra effect: safer than declared |
| `git_add` | `destructiveHint: false` | Replaces a version that was already staged: contradicted |

<!-- /table:mismatches -->

Four tools are safer than they say, because a second call hits an error and changes nothing. The one contradiction is arguable. `git_add` declares itself non-destructive, but it replaces a version of the file that was already staged. The specification doesn't define "destructive update" tightly enough to settle that, so the probe hands the row to a person.

The declarations are also inconsistent among tools that behave alike. `copy_file`, `delete_file` and `delete_directory` declare themselves idempotent. `move_file` doesn't. On a repeat, all of them answer with an error and change nothing.

### Prior art and upstream status

I checked these public threads on 31 December 2026, after the probe. I should have done it before.

- **`edit_file`, one process.** Issue [#5856](https://github.com/modelcontextprotocol/servers/issues/5856) reported that two concurrent calls could both succeed while one edit was lost. [#5902](https://github.com/modelcontextprotocol/servers/pull/5902) fixed that by queuing calls to the same file. It shipped in server-filesystem 2.4.3. I pinned 2.6.0, which fits my result of no wrong races inside one process.
- **`edit_file`, two processes.** The same change made a call fail if the file had changed since it was read. That is the polite refusal I saw in 6 of 10 races. It narrows the gap without closing it: in the maintainer's own test after the fix, 8 of 20 two-process trials still lost an edit silently. [#5903](https://github.com/modelcontextprotocol/servers/issues/5903) tracked this and was closed by a documentation change, [#5920](https://github.com/modelcontextprotocol/servers/pull/5920), with the statement that no cross-process lock will be built. So this is documented behaviour, and the advice is the same as mine: edit a shared file through one server.
- **`git_merge`.** [#5755](https://github.com/modelcontextprotocol/servers/issues/5755) asked for a warning about processes that change the working tree while a Git command runs. It was closed as not planned, because the trusted-repository model in [#5839](https://github.com/modelcontextprotocol/servers/issues/5839) covers it. That thread is about an untrusted process, not two ordinary merges. The wrong index comes from Git, as [a small script](https://github.com/rubenjohnmendoza-dev/essays/blob/main/scripts/plain_git_merge.py) without any server shows. The "unchanged" message comes from the server. I searched the tracker and found no report of that message. A search can miss things, and I haven't filed it.
- **`git_commit`.** My probe saw no wrong race here. Later on the same day as this check, a harder test found one, and I filed it as [#6065](https://github.com/modelcontextprotocol/servers/issues/6065). If another Git process commits at the same moment, both can report success while one commit is lost or undone. That happened in 11 of 40 forced collisions on Windows, and never with plain Git. The maintainers haven't answered yet. [#6061](https://github.com/modelcontextprotocol/servers/pull/6061) changed the same tool for another reason, and doesn't fix this.
- **Git security fixes.** [Release v2.7.0](https://github.com/modelcontextprotocol/servers/releases/tag/v2.7.0) fixed 20 advisories in mcp-server-git 2026.12.5, and [v2.8.0](https://github.com/modelcontextprotocol/servers/releases/tag/v2.8.0) adopted Git's own trust model. I pinned 2026.12.25, which is later than both. Nothing in this essay is a security finding.
- **`git_add` hints.** The values I call arguable were proposed in [#3573](https://github.com/modelcontextprotocol/servers/issues/3573), and a maintainer reviewed and approved them in [#3589](https://github.com/modelcontextprotocol/servers/pull/3589). The reasoning was that staging can be reversed with a reset. My case is narrower: a reset doesn't bring back a different version that was already staged.
- **`memory`.** Two processes once discarded each other's writes there as well ([#4797](https://github.com/modelcontextprotocol/servers/issues/4797)). That server now takes a lock across processes, and none of its tools failed my races.

## A formal model of the order

The probe describes single calls. Workflows fail between calls, so I modelled one in TLA+ and checked it with TLC, a model checker that visits every reachable state within the limits you set.

The workflow is ordinary: reserve stock, charge a card, get a person's approval, ship. The three steps live on three servers, and each has an undo: release, refund, recall. In the model, requests can be lost, late or repeated, the orchestrator can crash and restart, servers can become unreachable, lookups can be stale and undos can fail. Child agents hold limited rights and a call budget. A counterparty outside the system can see some effects and *react* to them.

That last part matters most. If a customer sees a shipment and cancels an order elsewhere, recalling the parcel restores your database and not their decision. A 2026 paper calls this [phantom compensation](https://arxiv.org/abs/2609.15397).

The unbroken design passed every invariant in four large runs:

<!-- table:safe -->

| Run | States generated | Distinct states | Depth | Time |
| --- | --- | --- | --- | --- |
| 1 order, 2 children, explicit message loss | 285,381,185 | 24,102,510 | 40 | 253 s |
| 1 order, 3 children | 41,319,899 | 4,685,640 | 38 | 77 s |
| 2 orders for the last unit, no partition | 62,144,199 | 6,372,792 | 46 | 117 s |
| Refunds that can't be deduplicated | 2,233,021 | 323,010 | 35 | 5 s |

<!-- /table:safe -->

Together that is 35,483,952 distinct states. It is still bounded: one or two orders, a few children, one crash. No single run covers everything at once.

A pass from a model checker is worth little until you know that the model can fail, so I checked that twice. TLC had to reach 7 interesting situations, such as an order being undone, refund included. Then I broke the design in 13 ways, one rule at a time. TLC found a counterexample for all 13, and the unbroken control passed each time with the same limits. Two of them are worth telling in plain language.

### Giving back a dead child's budget

The rule: a task may make at most 4 calls. The orchestrator gives each child agent 2.

The change I made sounds fair: when a child dies, its grant goes back to the pool. [TLC's trace](https://github.com/rubenjohnmendoza-dev/exogenous-mcp/blob/eecd014/docs/counterexamples/07-budget-returned-on-death.md) needs 12 states:

1. Child 1 gets 2 calls and child 2 gets 2. The pool is empty.
2. Child 1 sends one call, then dies.
3. Its full grant of 2 returns to the pool, although one call was used.
4. Child 3 is created with those 2 calls.
5. Child 2 sends 2 calls and child 3 sends 2.

That makes 5 calls on a budget of 4. Every step looks right locally. The bug is that the refund uses the size of the grant and not what was left of it. The safe design burns the remainder, which wastes some budget and needs no trust in anybody's count after a crash. Returning the exact remainder could also work if a gateway outside the child keeps the count. I didn't model that variant.

### Shipping before charging

Swap two steps, so that the order is reserve, ship, charge. In the [counterexample](https://github.com/rubenjohnmendoza-dev/exogenous-mcp/blob/eecd014/docs/counterexamples/06-ship-before-charge.md), the parcel ships, the charge is refused, and the orchestrator correctly recalls the parcel. The customer has already acted on the shipment. Every system is consistent and the outcome is wrong.

My first thought was that this was only late news: the customer reacted to something already recalled. So I added a [variant](https://github.com/rubenjohnmendoza-dev/exogenous-mcp/blob/eecd014/docs/counterexamples/13-ship-before-charge-prompt-news.md) in which the customer can only react while the shipment still stands. It fails as well, also in 22 states, because the reaction fits in the gap between "charge refused" and "recall done".

Then I checked all 6 orders of the three steps. If only the shipment is visible to the customer, 2 of the 6 are safe, the ones that ship last. If the customer can see the charge too, 0 of 6 are safe. Whichever visible step goes first, the next one can still be refused. No ordering trick fixes that. The tools would have to offer something new, such as a hold that the customer doesn't see.

I find this the most useful output of the model. A planner needs a way to say "there is no safe version of this".

## Repairing plans, and testing the repairs

The model covers one fixed workflow. For arbitrary ones I wrote a smaller checker in TypeScript. It takes a list of tool calls and the measured contract of each tool, and explores lost answers, refusals, one repeat by the agent, stale lookups, races, failing undos and outside reactions. When it finds a way to go wrong, a repair step answers it with one of 11 operators: look before retrying, send a stable key, ask a person first, save the old value, move the visible step last, and so on. Then it checks again. At the end it takes away every guard that turns out not to be needed.

```mermaid
flowchart LR
  P[Probe data] --> C[Measured contract<br/>of each tool]
  W[Workflow] --> K{Can it<br/>go wrong?}
  C --> K
  K -->|counterexample| R[Repair:<br/>one operator]
  R --> K
  K -->|no operator left, and<br/>a full search agrees| N[No safe plan:<br/>not started]
  K -->|safe| M[Mediator runs<br/>the plan]
  M --> S[Real MCP servers]
  M -->|can't be sure| H[A person]
```

Here is one repair from start to end. The workflow is "ship, then reserve", the stock is gone, and the customer reacts at once. The checker found 7 counterexamples in a row:

```mermaid
flowchart TD
  A["Ship goes out with no approval"] -->|ask-first| B["The agent repeats the shipment"]
  B -->|recognise-repeats| C["Ship: answer lost, sent again"]
  C -->|lookup-before-retry| D["Reserve: answer lost, sent again"]
  D -->|stable-key| E["Reserve refused, shipment still out"]
  E -->|reorder: ship last| F["A person says no, reservation left over"]
  F -->|add-undo| G["The undo is retried past the budget"]
  G -->|limit-calls| Z["No counterexample left:<br/>reserve, then ship"]
```

Across 56 workflows (14 for development, 42 held out), all 56 were unsafe as given. 52 were repaired. For 4, a full search over every allowed order and choice of undos found nothing safe, and those are not started.

"All 56 unsafe" says less than it seems. The starting plan retries blindly, asks nobody and undoes nothing, and the checker assumes that any answer can be lost. Under those assumptions, almost anything fails.

### Four ways to run the same workflow

I ran the held-out workflows on real server processes with injected faults, 3 times each, in 4 arms. The same mediator runs all four, and only the guards differ:

- **Naive** sends again when there is no answer.
- **Annotations** trusts what the tools declare, asks a person where they declare risk, and undoes on refusal.
- **Contracts** picks the best guard for each step from the probe data, but never looks at the plan as a whole.
- **Repaired** runs the checked plan, or refuses to start.

<!-- table:heldout -->

|  | Naive | Annotations | Contracts | **Repaired** |
| --- | --- | --- | --- | --- |
| **Harm-free workflows** | **2 of 30** | **17 of 30** | **25 of 30** | **28 of 30** |
| 95% interval | 2–21% | 39–73% | 66–93% | 79–98% |
| Duplicate effects | 45 | 12 | 6 | 6 |
| Lost effects | 0 | 1 | 0 | 0 |
| Phantom compensation | 0 | 6 | 9 | 0 |
| Effects left behind | 33 | 0 | 0 | 0 |
| Done without approval | 45 | 15 | 0 | 0 |
| Wrong race results | 3 | 3 | 0 | 0 |
| *False blocks* | 0 | 12 | 6 | 9 |
| *Unknown outcomes for a person* | 0 | 27 | 9 | 9 |
| *Approvals asked* | 0 | 93 | 48 | 30 |

<!-- /table:heldout -->

A workflow counts as harm-free only if none of its 3 runs did harm. The other rows count events or runs. False blocks aren't harm, but they are a cost: the work could have been done and wasn't.

Naive retry is a low bar, because it has no approval step and no undo, so much of its harm is certain. The comparison that matters is contracts against repaired, and that lead is thin. It rests on 3 workflows. On those paired results, an exact sign test gives p = 0.25. In 2 of the 3, the repaired arm avoided harm by not starting. The second set adds one more workflow in the same direction.

What the repair does change is the *kind* of failure. Phantom compensation goes from 9 cases to 0. In the contracts arm, each guard was right for its own step and the order was wrong. No amount of care at a single step can find that.

The table also hides something that I only saw while writing this essay. "Harm-free" includes the runs that stopped and handed the case to a person. So I counted again from the raw file, asking for the stricter thing: no harm, *and* the workflow ended by itself in the state the scenario calls for.

<!-- table:finished -->

| Harm-free, and finished as intended without a person | Naive | Annotations | Contracts | **Repaired** |
| --- | --- | --- | --- | --- |
| 30 held-out workflows | 2 | 7 | 20 | 20 |
| 12 more, in the second set | 0 | 5 | 10 | 11 |

<!-- /table:finished -->

By that measure, contracts and repaired tie at 20 of 30. The repair fixed one workflow that contracts got wrong, and refused another that contracts completed. (Two more refusals count as unfinished here, although nothing was left standing.) So the whole-plan check bought fewer harmful endings and no more finished work. If somebody shows you only the first table, ask for the second.

### What it still gets wrong

Two held-out workflows beat the repaired arm. In `h19`, the lookup stayed out of date for longer than the 400 ms the mediator assumes, so it believed "not found" and booked twice. In `h27`, the network delivered one call to the server twice, and the server had no key to notice. The first is a wrong assumption about time. The second can't be fixed by any client.

Then there is the time it costs. With no faults, the repaired plan added at most 2.2 ms to the median of a whole workflow:

<!-- table:latency -->

| Median time for a whole workflow, no faults | Naive | Annotations | Contracts | **Repaired** |
| --- | --- | --- | --- | --- |
| Reserve, book, ship | 14.9 ms | 15.4 ms | 17.2 ms | 17.1 ms |
| Note, edit, branch | 156.2 ms | 159.2 ms | 155.6 ms | 156.7 ms |
| Reserve, book, send, confirm | 17.3 ms | 17.8 ms | 19.6 ms | 19.5 ms |

<!-- /table:latency -->

After a lost answer it waits at least 400 ms to look twice. Approvals were instant in this test. With a real person, they would be nearly all of the elapsed time.

## What broke in my own work

This is the section I would read first if somebody else had written the essay.

**The first probe run blamed the servers for my mistakes.** It had 2,136 trials, and some of its conclusions were wrong. It counted a clean refusal in a race as a wrong result. It compared error messages word for word, so two servers that refused the same call in different words looked different. And its lookup for `write_file` read the wrong file.

Applied to its own data, the first version of my rules flags 9 official tools in races between two processes. The corrected run flags 4, of which 2 are truly wrong and 2 only refuse politely. I found the mistakes by reading the most surprising rows next to their evidence, before publishing any of it. Run 1 is still in the history at `8f13369`. The method file lists what changed, and all the data was collected again.

**I didn't check the issue tracker.** My first published write-up presented the `edit_file` race as a finding, without a word about [#5856](https://github.com/modelcontextprotocol/servers/issues/5856) or [#5903](https://github.com/modelcontextprotocol/servers/issues/5903). The README of the very version I pinned describes the behaviour. A search before the first trial would have told me what to expect, and which part was worth measuring. The measurement stands. The framing was wrong, and I have corrected it in the [write-up](https://github.com/rubenjohnmendoza-dev/exogenous-mcp/blob/fc9cf74/docs/probe-results.md#prior-art-and-upstream-status) and here.

**A number I reported had no source.** In a progress report on the formal model, I filled the "states generated" cell of the liveness run with a loose round figure instead of looking it up. TLC's log says 3,248,993 states, at a depth of 32. The loose figure was never in a committed file, so the repository can't show you the mistake. You have my word for it, and that is the weakest evidence in this essay. The correction is why every number here now has to pass a script.

The logs do show a related trap. The run *without* fairness assumptions is meant to fail, and it stops at the first violation. It had seen 102,577 distinct states in one commit and 85,651 in the next, from the same check. With several workers, that count is an accident of scheduling. The verdict means something, and the count doesn't.

**My grading missed a kind of harm.** In held-out workflow `h14`, the annotation arm repeated an undo that a tool wrongly declares idempotent, and stock appeared from nowhere. The run was graded as free of harm, because the grader counted the plan's own effects and never compared the whole state. No automatic check caught it. I noticed it while reading the results.

I could have changed the grader and scored the same runs again. That means changing the rules after seeing the answers. So the first table stays as it was, 17 of 30 for annotations, with a note that this is too kind. I added a "not restored" measure and 12 new workflows, committed them together, and ran them once with the system unchanged:

<!-- table:heldout2 -->

|  | Naive | Annotations | Contracts | **Repaired** |
| --- | --- | --- | --- | --- |
| **Harm-free workflows** | **0 of 12** | **8 of 12** | **11 of 12** | **12 of 12** |
| 95% interval | 0–24% | 39–86% | 65–99% | 76–100% |
| Duplicate effects | 6 | 3 | 0 | 0 |
| Lost effects | 0 | 0 | 0 | 0 |
| Phantom compensation | 0 | 3 | 3 | 0 |
| Effects left behind | 33 | 0 | 0 | 0 |
| Done without approval | 15 | 3 | 0 | 0 |
| Wrong race results | 0 | 0 | 0 | 0 |
| Not restored | 0 | 3 | 0 | 0 |
| *False blocks* | 0 | 0 | 0 | 0 |
| *Unknown outcomes for a person* | 0 | 3 | 0 | 0 |
| *Approvals asked* | 0 | 39 | 15 | 12 |

<!-- /table:heldout2 -->

The new measure caught the annotation arm in `k01`, the case it was written for.

I should be plain about what "held out" means here. The scenarios, the grader and the system have the same author, and the commits are minutes apart. The history shows the order in which things were fixed. It doesn't show independence.

**The repair kept a retry it shouldn't have.** If a prompt repeat of a tool was harmless, the plan sent the call again without looking. My own probe had shown that a late repeat of the same tools does harm, and nobody knows in advance how late a retry will be. I found the contradiction by comparing the written policy with the code, before freezing the method.

**A safety net had no test.** To check my tests, scripts break the code in one place at a time, and a test has to fail. On its first pass over the repair and benchmark code, 55 of 56 broken versions were caught. The one that got through was the search that confirms "no safe plan". It worked, but nothing would have told me if it stopped. The current scripts make 58 breaks there and 47 in the probe, and all are caught.

The same exercise found gaps in three other projects:

- In [Gatekeeper](https://github.com/rubenjohnmendoza-dev/gatekeeper-mcp), a server where a person must approve what an agent proposes, 5 broken controls went unnoticed. In two of them, the test used a fake code that would have been refused anyway.
- In [Agent Ops Workbench](https://github.com/rubenjohnmendoza-dev/agent-ops-workbench), 4 of 69 ended in a script error that looked almost like a catch, and behind it two controls had no test.
- In [Incident Room](https://github.com/rubenjohnmendoza-dev/incident-room), an incident simulator, 3 of 73 got through. One was a scoring rule whose reference value moved along with the bug.

In each case the control itself worked. What was missing was proof.

**One check held up, with a caveat.** The TypeScript checker and TLC were given the same 112 plans: 56 workflows, before and after repair. They agreed on all 112. For the 52 safe plans, they had to reach the same number of states, and for the 60 unsafe ones, a counterexample of the same length. That is good evidence against coding slips in either one. It is no evidence against a wrong idea that both share, because one author wrote both.

## What to do if you deploy MCP write tools

These follow from the measurements unless I say otherwise.

1. **Read `idempotentHint: true` as "a prompt repeat is harmless".** It isn't permission to retry after a timeout, a crash or a queue. All 14 official tools that declare it still acted on a late repeat.

2. **Look before you retry, and decide what "not found" means.** Finding the record settles the question. Not finding it may only mean that you looked too early. For a private, reversible write, look twice with a known delay and then retry. For anything visible or irreversible, hand "not found" to a person. Measure the delay for each system, because mine was a guess and `h19` broke it.

3. **Don't treat an error on a retry as failure.** "Already exists" after a lost answer is often the receipt for the first call. Look, then decide.

4. **Keep your own record of intent.** Write down what you are about to send before sending it, and recognise a repeat by its business meaning. When an agent plans again, it may use a new call ID and new words. In a small test with DeepSeek as the agent, a proxy that did this cut runs with a duplicate or wrong refund from 8 of 30 to 0 of 30. It also held back a needed refund in 6 of 30. Budget for both numbers.

5. **Model the undo as a step that can fail.** It can be refused, lose its answer, or do harm when repeated. For 7 of the 23 tools, an exact undo worked only if the caller had saved something first. By the time you need the old value, it's too late to read it.

6. **Put the step that outsiders can see last, behind everything that can still be refused.** If two steps are visible, look for a hold or a draft state. If there is none, say so before starting.

7. **Test with two server processes, not two calls.** In one process, none of the 23 tools gave a wrong result in a race. Between two processes, 2 did. With stdio servers, two clients usually means two processes. Send calls to a raced tool through one process, one at a time.

8. **Fail closed when no safe order exists, and count what that costs.** The repaired arm had 9 false blocks in 90 runs. In the workbench, 2 of 30 harmless cases were blocked, both for the same reason: a carrier with no safe plan. A safety result without its false-block count is half a result.

9. **Never refund a grant after a crash.** Refund what a trusted counter says is left, or nothing.

10. **Tie each contract to a version, and probe again after an update.** Mine hold for pinned versions, on the arguments I tried.

If you *write* servers, I would ask for two things. Accept a key, keep it across restarts, and remember refusals as well as successes. In the model, a server that forgets a refusal lets an old copy of a refused request succeed after the order is closed. And offer a precondition, such as "only if the version is still X", so that a late call can fail by itself. That second request is my opinion. I haven't measured a server that does it.

## Honest limits

- **Same author throughout.** The system, the workflows, the faults, the labels and the tests come from one process, with an AI model doing most of the writing. Nobody independent has checked them.
- **Small samples.** There are 30 and 12 held-out workflows, and 3 runs of one workflow are much alike. The intervals for contracts (66–93%) and repaired (79–98%) overlap.
- **Ten races can miss a rare fault.** "None went wrong" means none in 10 tries for each case. `git_commit` shows how little that is: it passed here and failed a harder test later.
- **Constructed cases.** The late repeats were built to do harm. I have no data on how often lost answers, late repeats or two-process races happen in real use.
- **No language model in the probe or the benchmark.** The agent is a script, so runs can be repeated. A real model will fail in ways that I didn't script.
- **No real users.** Nothing here has run in production, and I haven't measured any time saved.
- **Bounded checking, not proof.** The limits are small, time isn't modelled, and servers in the model keep their promises. No tool links the TLA+ model to the running code.
- **One orchestrator.** It can crash and come back. Two running at once, a split brain, is outside every model I have.
- **One Windows computer.** The races depend on file locking, which works differently on other systems. The 3 of 10 and 7 of 10 belong to that machine, and shouldn't be quoted as rates. The lost edit isn't only a Windows effect, because [#5856](https://github.com/modelcontextprotocol/servers/issues/5856) reproduced it on macOS. For `git_merge` I have only my own machine.
- **One result not reported.** The `edit_file` race is known and documented upstream. I haven't filed the `git_merge` message.

## What I would do with another month

In this order, as priorities and not promises:

1. **Report the `git_merge` message upstream,** once [#6065](https://github.com/modelcontextprotocol/servers/issues/6065) has an answer and if a new search still finds nothing. That helps other people soonest.
2. **Get somebody else to write the next held-out set.** One set by a stranger would be worth more than several of mine.
3. **Replace the 400 ms guess** with a measured delay for each lookup, and make the plan depend on it.
4. **Put a real model in the loop** of the multi-step benchmark, with the same 4 arms, and see whether the scripted ranking holds.
5. **Model two orchestrators** on one order. It's the gap I trust least.
6. **Probe servers that accept keys,** to see whether they survive restarts and remember refusals.

## Appendix: sources and how to run it

Every numeric claim above is listed in [the fact check](fact-check.md) with its file, line and commit, or with a public address where the source is upstream. The tables are generated from the raw data by `scripts/build.py`, which fails if a number in the text has no entry.

<!-- table:sources -->

| Part of the essay | Repository and commit | Raw data | Write-up |
| --- | --- | --- | --- |
| Probe | exogenous-mcp `eecd014` | `data/probe-raw.jsonl`, `contracts.json`, `mismatches.csv` | `docs/probe-method.md`, `docs/probe-results.md` |
| Formal model | the same | `formal/results.json`, `formal/logs` | `docs/formal-model.md`, `docs/counterexamples` |
| Repair and benchmark | the same | `data/bench-*.jsonl`, `repairs.json`, `plans-tlc.json`, `latency.json` | `docs/phase-c-method.md`, `docs/phase-c-results.md` |
| Census, model test | chronicle `2b7911c` | `census/data`, `bench/results` | `README.md` |
| Broken controls | gatekeeper-mcp `3aa83af`, incident-room `d35ffb9`, agent-ops-workbench `b7efa9b` | each project's sabotage script | each postmortem. Gatekeeper's is in AI-Portfolio-2027 `40475d4` |
| False blocks | agent-ops-workbench `b7efa9b` | `results/redteam.json` | `README.md` |

<!-- /table:sources -->

**Set up.** The commit below has the same data and code as `eecd014`, with newer notes and a new checksum for TLC. You need Node 24 or later, Git, [uv](https://docs.astral.sh/uv/), Java 11 or later and Python 3.11 or later.

```sh
git clone https://github.com/rubenjohnmendoza-dev/exogenous-mcp
cd exogenous-mcp
git checkout 05cc8d8
npm ci --ignore-scripts
(cd servers/git && uv sync --no-build)
(cd servers/sqlite && uv sync --no-build)
```

**Check the published numbers against the raw data.** This calls no tools:

```sh
node src/probe/report.ts --check
node src/bench/report.ts --check
```

**Run TLC.** Download it first, as described in `tools/README.md`. Upstream rebuilds that release file in place, so the checksum can change. The README says what to do then, and which build made the recorded results.

```sh
python formal/check.py --quick   # all but the three longest runs, about a minute
python formal/plans.py           # the 112 plans
python formal/check.py           # everything, about nine minutes on 16 threads
```

**Run the probe or the benchmark.**

```sh
node src/probe/run.ts --mocks    # mock servers only
node src/bench/run.ts dev        # development workflows on all four arms
npm run demo                     # one repair, step by step
```

A full probe run needs `data/probe-raw.jsonl` out of the way, and the held-out sets refuse to run a second time. The first run's data is in `git show 8f13369:data/probe-raw.jsonl`.
