# 56.356 SCM_RIGHTS fd / flock audit checklist

- [ ] AF_UNIX socket pair is used only for local descriptor transfer.
- [ ] Exactly one SCM_RIGHTS descriptor is sent and received.
- [ ] Receiver checks message payload and MSG_CTRUNC.
- [ ] Receiver checks `FD_CLOEXEC` after `MSG_CMSG_CLOEXEC`.
- [ ] Directory-fd case compares receiver directory and sidecar dev/inode with sender snapshots.
- [ ] Sender closes its directory fd after send; receiver still uses the transferred reference.
- [ ] Sidecar lock conflict is tested using an independent open in receiver.
- [ ] Already-locked sidecar-fd case explicitly verifies receiver LOCK_UN changes sender's shared flock.
- [ ] Post-transfer lock probe uses a fresh open file description, not a duplicate.
- [ ] Test is labeled Linux-only and independent from production checkpoint behavior.
- [ ] No production lock protocol or schema is changed without approval.
