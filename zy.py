import pexpect, sys
host, pw = sys.argv[1], sys.argv[2]
cmds = sys.argv[3:]
c = pexpect.spawn(f"ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAuthentication=no -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 admin@{host}", encoding="utf-8", timeout=15)
c.logfile_read = sys.stdout
i = c.expect(["[Pp]assword:", pexpect.EOF, pexpect.TIMEOUT])
if i != 0: sys.exit("no password prompt")
c.sendline(pw)
i = c.expect([r"GS1920\S*[#>]", "[Pp]assword:", pexpect.EOF, pexpect.TIMEOUT])
if i != 0: sys.exit("\nLOGIN FAILED")
for cmd in cmds:
    c.sendline(cmd)
    while True:
        i = c.expect([r"GS1920\S*[#>]", r"-- more --.*", r"\[y/N\]", pexpect.EOF, pexpect.TIMEOUT])
        if i == 1: c.send(" "); continue
        break
    if i >= 3: break
c.sendline("exit"); c.close()
