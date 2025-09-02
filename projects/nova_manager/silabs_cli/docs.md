## test nhanh
```bash

ls /dev/ttyACM*
lsusb
sudo ./commander-cli flash /home/nvd/SilabsFlasher/SimplicityCommander-Linux/firmwares/bt_soc_nova_freertos_green.hex

sudo ./commander-cli adapter probe

sudo ./commander-cli adapter fwupgrade


sudo /home/nvd/SilabsFlasher/myenv/bin/python3 silabs_comm.py 

```
Kit Information:
=======================================
Kit Name        : xG26 Dev Kit
Kit Part Number : DK2608A Rev. A00
J-Link Serial   : 440345904
Debug Mode      : MCU
Debug Part      : EFR32MG26B510F3200IM68-B
AEM Supported   : False
VCOM Supported  : True
IP Supported    : False
VCOM Port       : ttyACM0
IP Address      : Unknown

Firmware Information:
=======================================
FW Version      : 2v0p0b393
Available FW Ver: 2v0p0

Board List:
=======================================
Name            : EFR32xG26 Dev Kit Board
Part Number     : BRD2608A Rev. A04
Serial Number   : 251200247
TargetDevice    : EFR32MG26B510F3200IM68-B
## cấu hình bootloader

Giá trị của SL_APPLICATION_SIGNATURE xác định loại chữ ký (signature type) mà ứng dụng được ký. Theo tài liệu Silicon Labs, các giá trị này được định nghĩa như sau:

0: APPLICATION_SIGNATURE_NONE
Ứng dụng không được ký.

1: APPLICATION_SIGNATURE_ECDSA_P256
Ứng dụng được ký bằng ECDSA-P256 (SHA-256 digest của ứng dụng được ký bằng ECDSA với đường cong NIST P-256).


2: APPLICATION_SIGNATURE_CRC32
Ứng dụng không được ký, nhưng có CRC-32 checksum.

```c
#define BTL_CORE_CONFIG_H

// <e BOOTLOADER_ENFORCE_SECURE_BOOT> Enable secure boot
// <i> Default: 0
// <i> Enforce signature verification on the application image in internal flash before every boot.
#define BOOTLOADER_ENFORCE_SECURE_BOOT                    1

// <q BOOTLOADER_FALLBACK_LEGACY_KEY> Allow use of public key from manufacturing token storage
// <i> Default: 1
// <i> Allow use of the public key from the manufacturing token storage for signature verification if the public key is not stored in Secure Element.
#define BOOTLOADER_FALLBACK_LEGACY_KEY                    1
```
## cấu hình app
```c
#ifndef APP_PROPERTIES_CONFIG_H
#define APP_PROPERTIES_CONFIG_H

#include "sl_application_type.h"
// Default: APPLICATION_SIGNATURE_NONE(0)
#define SL_APPLICATION_SIGNATURE               1 // ECDSA-P256

// Location of the signature
// Default: 0xFFFFFFFF
#define SL_APPLICATION_SIGNATURE_LOCATION      0xFFFFFFFF
//...
// </h>

#endif // APP_PROPERTIES_CONFIG_H
```
## 1. keys
```bash

./commander-cli util genkey --type ecc-p256 --privkey private_key.pem --pubkey public_key.pem

```
## 2.Ký firmware

```bash
# Chuyển đổi file .hex sang .bin
srec_cat fw.hex -Intel -o fw.bin -Binary
# BOOTLOADER
sudo ./commander-cli convert /home/nvd/SilabsFlasher/SimplicityCommander-Linux/firmwares/Bluetooth-Apploader-OTA-DFU.s37 --secureboot --keyfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/private_key.pem --verify /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/public_key.pem --outfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/Bluetooth-Apploader-OTA-DFU.s37

sudo ./commander-cli gbl create /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/Bluetooth-Apploader-OTA-DFU.gbl --bootloader /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/Bluetooth-Apploader-OTA-DFU.s37

# RED APP
sudo ./commander-cli convert /home/nvd/SilabsFlasher/SimplicityCommander-Linux/firmwares/bt_soc_nova_freertos_red.s37 --secureboot --keyfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/private_key.pem --verify /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/public_key.pem --outfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_red.s37

sudo ./commander-cli gbl create /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_red.gbl --app /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_red.s37


# GREEN APP
sudo ./commander-cli convert /home/nvd/SilabsFlasher/SimplicityCommander-Linux/firmwares/bt_soc_nova_freertos_green.s37 --secureboot --keyfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/private_key.pem --verify /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/public_key.pem --outfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_green.s37

sudo ./commander-cli gbl create /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_green.gbl --app /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_green.s37
```

## 3. Ghi khóa công khai và kích hoạt Secure Boot

SE Firmware version   : 2.2.4
Serial number         : 000000000000000094a081fffed047c1
Debug lock            : Disabled
Device erase          : Enabled
Secure debug unlock   : Disabled
Tamper status         : OK
Secure boot           : Disabled
Boot status           : 0x20 - OK
Command key installed : False
Sign key installed    : False


```bash
./commander-cli security writekey --command /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/public_key.pem --sign /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/public_key.pem

sudo ./commander-cli security status

sudo ./commander-cli security writeconfig --configfile /home/nvd/SilabsFlasher/SimplicityCommander-Linux/security_config.json

```


Command public key stored in:

/root/.config/SiliconLabs/commander/SecurityStore/device_000000000000000094a081fffed047c1/command_pubkey.pem
DONE


SE Firmware version   : 2.2.4
Serial number         : 000000000000000094a081fffed047c1
Debug lock            : Disabled
Device erase          : Enabled
Secure debug unlock   : Disabled
Tamper status         : OK
Secure boot           : Enabled
Boot status           : 0x20 - OK
Command key installed : True
Sign key installed    : True
DONE

## 4. Flash firmware ký

```bash
 ./commander-cli util appinfo /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_red.gbl
 
sudo ./commander-cli security erasedevice

sudo ./commander-cli device reset

sudo ./commander-cli flash /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/Bluetooth-Apploader-OTA-DFU.gbl

# RED APP
sudo ./commander-cli flash /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_red.gbl
# GREEN APP
sudo ./commander-cli flash /home/nvd/SilabsFlasher/SimplicityCommander-Linux/signed_firmware/bt_soc_nova_freertos_green.gbl
# Unsigned APP
sudo ./commander-cli flash /home/nvd/SilabsFlasher/SimplicityCommander-Linux/firmwares/bt_soc_nova_freertos_green.s37


sudo ./commander-cli security status
```


(myenv) nvd@orangepi3b:~/SilabsFlasher/SimplicityCommander-Linux/commander-cli$ sudo ./commander-cli security status --trustzone
SE Firmware version   : 2.2.4
Serial number         : 000000000000000094a081fffed047c1
Debug lock            : Disabled
Device erase          : Enabled
Secure debug unlock   : Disabled

Debug lock state: Unlocked

TrustZone Config:
Non-secure, invasive debug lock     (DBGLOCK)  : Unlocked
Non-secure, non-invasive debug lock (NIDLOCK)  : Unlocked
Secure, invasive debug lock         (SPIDLOCK) : Unlocked
Secure, non-invasive debug lock     (SPNIDLOCK): Unlocked

TrustZone State:
Non-secure, invasive debug lock state     (DBGLOCK)  : Unlocked
Non-secure, non-invasive debug lock state (NIDLOCK)  : Unlocked
Secure, invasive debug lock state         (SPIDLOCK) : Unlocked
Secure, non-invasive debug lock state     (SPNIDLOCK): Unlocked

Tamper status         : OK
Secure boot           : Disabled
Boot status           : 0x20 - OK
Command key installed : True
Sign key installed    : True
DONE


## 5. Unlock debug

```bash

# enable Secure Debug Unlock
sudo ./commander-cli security lockconfig --secure-debug-unlock enable

# lock device
sudo ./commander-cli security lock

# status 
sudo ./commander-cli security status
-----------------------------------
# create unlock command inn device
sudo ./commander-cli security gencommand --action debug-unlock

# create access_certificate
sudo ./commander-cli security gencert --command-key /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/private_key.pem -o /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/access_certificate.bin

# unlock
sudo ./commander-cli security unlock --cert /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/access_certificate.bin --cert-privkey /home/nvd/SilabsFlasher/SimplicityCommander-Linux/keys/private_key.pem

```

Xóa flash xóa ram nếu muốn tắt debug

sudo ./commander-cli security erasedevice