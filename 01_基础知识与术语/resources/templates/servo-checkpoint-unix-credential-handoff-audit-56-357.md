# 56.357 AF_UNIX peer credential and fd handoff audit

- [ ] SO_PEERCRED is captured before child inherits the socketpair endpoint.
- [ ] Child sends SCM_RIGHTS in the same sendmsg as the test payload.
- [ ] Receiver enables SO_PASSCRED before receiving the message.
- [ ] recvmsg buffer reserves space for both SCM_RIGHTS and SCM_CREDENTIALS.
- [ ] Receiver rejects MSG_CTRUNC and checks exact received FD count.
- [ ] SCM_CREDENTIALS PID is compared with actual child PID.
- [ ] SCM_CREDENTIALS UID/GID semantics are recorded as real UID/GID.
- [ ] Received descriptor is checked for inode identity and FD_CLOEXEC.
- [ ] Separate pathname-connect test compares SO_PEERCRED with child connector PID.
- [ ] No production UID/GID allowlist is invented or changed.
