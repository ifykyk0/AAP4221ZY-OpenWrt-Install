### Getting Root Shell on Stock FW


  ### Step 1: Log into the Web Interface

  Open Chrome and go to https://192.168.1.1. Log in with the admin credentials. If this is your first login, use the password printed on the  router label , the router will ask you to set a new password.

  ### Step 2: Download Config Backup

  Open Chrome DevTools (F12 → Console tab) and paste:

```
  (async () => {
      await fetch('/cgi-bin/backupRestore.cgi', {
          method: 'POST',
          body: new URLSearchParams({ configFilter: '1' })
      });
      await new Promise(r => setTimeout(r, 2000));
      const cfg = await fetch('/romfile.cfg');
      const blob = await cfg.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'config.cfg';
      a.click();
  })();
```

  This downloads `config.cfg`.

  ### Step 3: Decrypt the Config

 ` openssl aes-256-cbc -md MD5 -k "eqceIcM3cBmbUnysiUw4uG4aVaPE31mh" -d -in config.cfg -out config.xml
`
  ### Step 4: Edit the Config

  Open `config.xml` in a text editor. Find the `<LoginPrivilegeMgmt>` section and make these changes:

  Change `UserLevel` from `1` to `0` 

`  <UserLevel PARAMETER="configured" TYPE="uint8" MAX="2" MIN="0">0</UserLevel>`

  Enable SSH  , find the `<SSH>` block and set:

```
  <SSH>
    <Type PARAMETER="configured" TYPE="string" LENGTH="64">all</Type>
    <Interface PARAMETER="configured" TYPE="string" LENGTH="64">LAN</Interface>
```

  Enable Telnet <TELNET> block and add/set the Interface line:

```
  <TELNET>
    <Type PARAMETER="configured" TYPE="string" LENGTH="64">all</Type>
    <Interface PARAMETER="configured" TYPE="string" LENGTH="64">LAN</Interface>
```

  ### Step 5: Re-encrypt the Config

`  openssl aes-256-cbc -md MD5 -k "eqceIcM3cBmbUnysiUw4uG4aVaPE31mh" -e -in config.xml -out config_modified.cfg`

  ### Step 6: Upload the Modified Config

  Back in Chrome DevTools Console (while still logged in), paste:

```
  (async () => {
      const input = document.createElement('input');
      input.type = 'file';
      input.accept = '.cfg';
      input.onchange = async () => {
          const file = input.files[0];
          const formData = new FormData();
          formData.append('tools_FW_UploadFile', file);
          formData.append('restoreFlag', '2');
          formData.append('postflag', '1');
          formData.append('HTML_HEADER_TYPE', '1');
          formData.append('act', '1');
          await fetch('/cgi-bin/backupRestore.cgi', { method: 'POST', body: formData });
      };
      input.click();
  })();
```

  A file picker opens m select `config_modified.cfg`. The router will reboot.

  ### Step 7: Connect via SSH

  Wait about 2 minutes for the router to reboot, then:

`  ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa admin@192.168.1.1`

  Password: your admin web interface password. You get a full root shell
