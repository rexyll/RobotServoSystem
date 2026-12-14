# Linux flock reader pressure / writer-intent gate audit template

## Environment
- Kernel:
- Distribution:
- Filesystem:
- Python:
- Commit:

## Reader pressure
- Initial reader held LOCK_SH:
- Writer blocked entry confirmed in /proc/locks:
- Number of late reader arrivals:
- Late readers admitted before initial reader release:
- Writer queue-to-acquire time:
- Does the time include process creation or test orchestration?:
- Observed acquisition order:

## Writer-intent gate
- Stable gate object:
- Lock order (reader and writer):
- Was gate held while writer waited for data lock?:
- Was gate retained for the complete data-exclusive interval?:
- Number of late readers blocked at gate:
- What happened after writer completion?:
- What happened after writer SIGKILL?:

## Fairness / safety checklist
- [ ] Do not infer FIFO or a maximum wait from finite runs.
- [ ] Distinguish getting the gate from getting the data lock.
- [ ] Verify all participants follow gate-before-data order.
- [ ] Identify behavior of multiple writers separately.
- [ ] Explain that advisory locks do not constrain non-cooperating I/O.
- [ ] Do not treat kernel rw_semaphore fairness as flock(2) fairness.
- [ ] Separate CI evidence from production implementation claims.

## Evidence
Attach exact CI job, /proc/locks observation, timing basis, kernel, filesystem and Python version.
