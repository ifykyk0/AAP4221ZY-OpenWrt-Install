<h1 align="center">Airtel AirFiber AAP4221ZY</h1>
<p align="center"><b>Install OpenWrt over root SSH or over UART .</b></p>


## Hardware


| Component | Details |
|---|---|
| SoC | MediaTek MT7981B (2x ARM Cortex-A53 @ 1.3 GHz) |
| RAM | DDR3 512 MB |
| Flash | SPI-NAND 512 MB (Micron, 4096 B page, 256 KiB block) |
| Ethernet | 3x Gigabit (1 WAN + 2 LAN): Airoha AN8855 switch (LAN) + MT7981 internal GbE PHY (WAN) |
| Wi-Fi | MediaTek MT7976, 802.11ax 2x2, 2.4 GHz + 5 GHz |
| PoE | WAN port provides PoE to the outdoor unit (GPIO 10) |
| LEDs | Internet (red, white, amber), Wi-Fi (blue), WAN port link/activity |
| Buttons | Reset, WPS |
| UART | 115200 8N1, 3.3 V |
| Bootloader | BL2, U-Boot, Zyxel zloader (dual boot `ubi` / `ubi2`) |

> [!WARNING]
> Both methods remove the stock firmware. The merged `ubi` covers the old `ubi2` and `zyubi` area, including the `poeconf` volume. The stock firmware can only be restored from a full NAND backup. If you have root SSH, make one first (method A, step 1).

> [!TIP]
> Whichever method you use, enable the serial console with `fw_setenv EngDebugFlag 0x01` before flashing. If a flash fails, the U-Boot shell over UART is the way back.

> [!NOTE]
> This is not an upstream OpenWrt build. It is built from a fork with [PR #26294](https://github.com/openwrt/openwrt/pull/26294) applied, which merges the `ubi`/`ubi2` partitions into the single 454 MiB layout this guide uses. That PR is still open and not yet merged into OpenWrt.


## Choose a method

| | **A: root SSH** | **B: UART** |
|---|---|---|
| Extra hardware | none | 3.3 V USB-UART adapter |
| Prerequisite | root shell on stock, stock running from the second bank (or moved there with step 0) | `EngDebugFlag` set to `0x01`  |
| Best for | no soldering or opening the case | stock bank unusable, or SSH is not possible |
| Details | [Method A](#method-a-before-you-start) | [Method B](#method-b-uart--tftp) |

## Download

Get the images from the [latest release](https://github.com/anishthevictorious/AAP4221ZY-OpenWrt/releases/latest) of the [AAP4221ZY-OpenWrt](https://github.com/anishthevictorious/AAP4221ZY-OpenWrt) build repo, and take every file from the **same release**.

| File | Method | Used for |
|---|---|---|
| `openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-factory.ubi` | A | Written to the first bank with `ubiformat` |
| `openwrt-mediatek-filogic-airtel_aap4221zy-initramfs-kernel.bin` | B | Booted over TFTP, runs from RAM only |
| `openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin` | A and B | Final install with `sysupgrade -n` |

Method A needs the `.ubi` and the sysupgrade image. Method B needs the initramfs image and the sysupgrade image.

> [!IMPORTANT]
> The images are built for the merged layout (454 MiB `ubi`, 20 MiB `zyubi`). Do not mix them with images built for a different layout.

## Contents

- [Download](#download)
- **Method A: root SSH**
  1. [Before you start](#method-a-before-you-start)
  2. [Step 0: stock on the first bank](#method-a-step-0-stock-running-from-the-first-bank)
  3. [Backup](#1-backup)
  4. [Upload the image](#2-upload-the-image)
  5. [Flash](#3-flash)
  6. [Finish the install](#4-finish-the-install)
- **[Method B: UART + TFTP](#method-b-uart)**

# Method A: root SSH

## Method A: before you start

- [ ] Root SSH on the stock firmware (`admin@192.168.1.1`).

    No root access yet? See [`instructions/AAP4221ZY.md`](instructions/AAP4221ZY.md) (or the automated [`instructions/aap4221zy.py`](instructions/aap4221zy.py)) to enable SSH/root on the stock firmware first.
- [ ] `openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-factory.ubi` ([download](#download))
- [ ] `openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin` ([download](#download))
- [ ] The PC is connected to a **LAN** port.
- [ ] The stock firmware runs from the second bank:

```sh
grep -o 'rootubi=[a-z0-9]*' /proc/cmdline
```

> [!IMPORTANT]
> The output must be `rootubi=ubi2`. If it is `rootubi=ubi`, do not continue yet. The first bank is in use and cannot be reformatted from the running system. Either move the stock firmware to the second bank with [step 0](#method-a-step-0-stock-running-from-the-first-bank), or use [method B](#method-b-uart--tftp).

> [!CAUTION]
> Do not use the WAN port. OpenWrt switches PoE on at boot, so the WAN port can carry PoE voltage.

The stock SSH server only offers legacy keys, so every `ssh` command below uses these options:

```
-o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa
```

## Method A, step 0: stock running from the first bank

Only needed when `/proc/cmdline` shows `rootubi=ubi`. The stock firmware is copied byte for byte into the second bank (`ubi2`), whose `zyfwinfo` gets sequence number `1` instead of `0`. zloader boots the bank with the higher sequence number, so it starts the copy and the first bank becomes free for OpenWrt.

> [!NOTE]
> Tested on one unit (stock firmware `AAP4221ZY_R_1.5`). The volume sizes below come from `ubinfo -d 0 -a` on that unit. Compare them with your own output and adjust. Do not touch `ubi` (mtd6) until the copy has booted.

**0.1 Keep a way back.** This enables the serial console, so a failed boot can be fixed from the U-Boot shell (method B, steps B.2 and B.3).

```sh
fw_setenv EngDebugFlag 0x01
fw_printenv EngDebugFlag
```

**0.2 Create the volumes in `ubi2`.** Keep this order so the volume IDs match the stock bank (kernel 0, rootfs 1, zyfwinfo 2, rootfs_data 3).

```sh
ubiattach -m 7 -d 2
ubimkvol /dev/ubi2 -N kernel   -s 3555328  -t dynamic
ubimkvol /dev/ubi2 -N rootfs   -s 21585920 -t dynamic
ubimkvol /dev/ubi2 -N zyfwinfo -s 253952   -t dynamic
ubimkvol /dev/ubi2 -N rootfs_data -m
```

**0.3 Copy kernel and rootfs**

```sh
cat /dev/ubi0_0 > /tmp/kernel.bin
cat /dev/ubi0_1 > /tmp/rootfs.bin
ls -l /tmp/kernel.bin /tmp/rootfs.bin      # 3555328 and 21585920 bytes
ubiupdatevol /dev/ubi2_0 /tmp/kernel.bin
ubiupdatevol /dev/ubi2_1 /tmp/rootfs.bin
```

**0.4 Copy `zyfwinfo` with sequence 1.** The sequence is stored little-endian in bytes 6 and 7. The checksum in bytes 254 and 255 is the 16-bit sum of the first 254 bytes, so raising the sequence from 0 to 1 raises it by one (`0x0cd4` to `0x0cd5` on the tested unit). Read your own value first if your stock firmware differs.

```sh
dd if=/dev/ubi0_2 of=/tmp/zyf_orig.bin bs=256 count=1 2>/dev/null
cp /tmp/zyf_orig.bin /tmp/zyf.bin
printf '\001' | dd of=/tmp/zyf.bin bs=1 seek=6 conv=notrunc 2>/dev/null
printf '\325' | dd of=/tmp/zyf.bin bs=1 seek=254 conv=notrunc 2>/dev/null
cmp -l /tmp/zyf_orig.bin /tmp/zyf.bin
```

`cmp -l` must print exactly two lines:

```
7   0   1
255 324 325
```

If it does not, stop and do not reboot. Otherwise write it:

```sh
ubiupdatevol /dev/ubi2_2 -s 256 /tmp/zyf.bin
```

**0.5 Verify the copy**

```sh
md5sum /dev/ubi0_0 /dev/ubi2_0
md5sum /dev/ubi0_1 /dev/ubi2_1
ubidetach -m 7
```

Each pair of hashes must be identical.

**0.6 Reboot and check**

```sh
reboot
```

After about two or three minutes (the first SSH attempt may be reset while the services start):

```sh
grep -o 'rootubi=[a-z0-9]*' /proc/cmdline
```

It must now print `rootubi=ubi2`. Continue with step 1. The first bank (`ubi`, mtd6) is free and is overwritten in step 3.

## 1. Backup

Run on the PC. On Windows use `cmd.exe`, not PowerShell, which corrupts binary output.

```bat
ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa admin@192.168.1.1 "cat /dev/mtd0" > flash-backup.bin
```

`mtd0` is the whole flash. The file must be exactly `536870912` bytes.

## 2. Upload the image

The stock firmware has no working `scp`, so the file is streamed through SSH.

```bat
ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa admin@192.168.1.1 "cat > /tmp/firmware.ubi" < openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-factory.ubi
```


Compare size and hash on the router:

```sh
ls -l /tmp/firmware.ubi
```


## 3. Flash

Everything here runs on the stock router.

**3.1 Write the OpenWrt UBI image to the first bank**

```sh
ubiformat /dev/mtd6 -y -f /tmp/firmware.ubi
ubiattach -m 6 -d 2
```

**3.2 Recreate `zyfwinfo`.** zloader refuses to boot without it, and `ubiformat` removes it.

```sh
ubirmvol /dev/ubi2 -N rootfs_data
ubimkvol /dev/ubi2 -N zyfwinfo -s 256 -t dynamic
printf '\105\130\131\132\002\000\263\025\000\001\000\000' > /tmp/zyfwinfo.bin
dd if=/dev/zero bs=1 count=242 >> /tmp/zyfwinfo.bin 2>/dev/null
printf '\033\002' >> /tmp/zyfwinfo.bin
ls -l /tmp/zyfwinfo.bin
ubiupdatevol /dev/ubi2_$(ubinfo -d 2 -N zyfwinfo | awk '/Volume ID/{print $3}') -s 256 /tmp/zyfwinfo.bin
```

`ls` must show 256 bytes.

**3.3 Create the overlay volume.** Without it `/etc` is read-only on the first boot and no network config is generated.

```sh
ubimkvol /dev/ubi2 -N rootfs_data -m
ubinfo -d 2 -a | grep Name
ubidetach -m 6
```

The list must contain `kernel`, `rootfs`, `zyfwinfo` and `rootfs_data`.

**3.4 Switch to the merged partition table**

```sh
fw_setenv mtdparts 'nmbm0:1024k(bl2),512k(u-boot-env),2048k(factory),1792k(fip),256k(zloader),465408k(ubi),20480k(zyubi)'
fw_printenv mtdparts
```

**3.5 Wipe the old stock banks and reboot**

> [!CAUTION]
> Point of no return. After this the stock firmware is gone.

```sh
mtd erase ubi2
mtd erase zyubi
reboot 
```

`mtd erase` takes the partition label (`ubi2`, `zyubi`). `mtd7`, `mtd8` and `/dev/mtdX` do not work.

The erase takes a few minutes and the SSH session may drop. Leave the router alone. If it has not restarted after about 10 minutes, power cycle it.

## 4. Finish the install

OpenWrt now answers on `192.168.1.1`.

Send the sysupgrade image and flash it:

```bat
scp -O openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin root@192.168.1.1:/tmp/
```

```sh
sysupgrade -n /tmp/openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin
```

The sysupgrade grows `rootfs_data` to the full partition and recreates the `poeconf` volume in `zyubi`.

# Method B: UART

This is the method from the original support PR ([#22809](https://github.com/openwrt/openwrt/pull/22809)).It needs a 3.3 V USB-UART adapter (115200 8N1) and a TFTP server on the PC.

## B.1 Enable the serial console

Console output is blocked by the U-Boot variable `EngDebugFlag`, which is `0x00` by default. With a root shell on the stock firmware:

```sh
fw_setenv EngDebugFlag 0x01
fw_printenv EngDebugFlag
reboot
```



## B.2 Enter the U-Boot shell

Connect the UART, power cycle the router and press Enter during the zloader window to get the `ZHAL>` prompt. `ATGU` has to be entered twice:

```
ZHAL> ATGU
[zloader reloads]
ZHAL> ATGU
MT7981>
```

## B.3 Boot the initramfs image over TFTP

Connect the PC to a **LAN** port, give it the address `192.168.1.2` and serve `openwrt-mediatek-filogic-airtel_aap4221zy-initramfs-kernel.bin` ([download](#download)) from your TFTP server.

```
MT7981> setenv ipaddr 192.168.1.1
MT7981> setenv serverip 192.168.1.2
MT7981> tftpboot 0x46000000 openwrt-mediatek-filogic-airtel_aap4221zy-initramfs-kernel.bin
MT7981> bootm 0x46000000
```

## B.4 Flash

When OpenWrt has booted from RAM, copy the sysupgrade image over and flash it:

```bat
scp -O openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin root@192.168.1.1:/tmp/
```

```sh
sysupgrade -n /tmp/openwrt-mediatek-filogic-airtel_aap4221zy-squashfs-sysupgrade.bin
```

The router reboots and zloader starts OpenWrt from flash. The sysupgrade writes `zyfwinfo`, updates `mtdparts`, and creates `poeconf`.

> [!NOTE]
> The initramfs kernel already sees the whole 454 MiB `ubi` partition, so the sysupgrade formats it completely. The manual `mtd erase ubi2` and `mtd erase zyubi` of method A, step 3.5 are not needed here.
