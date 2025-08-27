# Secure Boot Configuration and Flashing Guide for EFR32MG26 with Simplicity Commander

This guide walks through configuring and using **Secure Boot** on the **EFR32MG26** using **Simplicity Commander CLI**. It includes steps for setting up the bootloader, generating keys, signing firmware, flashing signed images, and verifying secure boot status.

> **Note**: This guide is tailored for the **EFR32MG26B510F3200IM68-B** chip, often used with the **xG26 Dev Kit (e.g. DK2608A)**.

---

## Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Bootloader and Application Configuration](#bootloader-and-application-configuration)
4. [Step-by-Step Process](#step-by-step-process)
5. [Diagnostics](#diagnostics)

---

## Overview

This guide enables secure firmware updates using **ECDSA-P256** signing. It ensures that only trusted firmware can boot by enabling **Secure Boot** and flashing signed `.gbl` files. You'll use Simplicity Commander CLI throughout.

---

## Prerequisites

* **Hardware**:

  * EFR32MG26B510F3200IM68-B (e.g., part of DK2608A Dev Kit)
* **Software**:

  * Simplicity Commander CLI for Linux ([Download](https://www.silabs.com/))
* **Firmware & Files**:

  * Bootloader: `<Bluetooth-Apploader-OTA-DFU.s37>`
  * Applications: `<bt_soc_nova_freertos_red.s37>`, `<bt_soc_nova_freertos_green.s37>`
  * Keys: `<private_key.pem>`, `<public_key.pem>`

---

## Bootloader and Application Configuration

### Bootloader (`BTL_CORE_CONFIG_H`)

Ensure these definitions are set:

```c
#define BOOTLOADER_ENFORCE_SECURE_BOOT    1
#define BOOTLOADER_FALLBACK_LEGACY_KEY    1
#define BTL_APPLICATION_BASE              0x08014000
```

### Application (`app_properties_config.h`)

Ensure these definitions are present:

```c
#define SL_APPLICATION_SIGNATURE               1  // ECDSA-P256
#define SL_APPLICATION_SIGNATURE_LOCATION      0xFFFFFFFF
#define SL_APPLICATION_VERSION                 1
#define SL_APPLICATION_TYPE                    APPLICATION_TYPE_BLUETOOTH_APP
```

---

## Step-by-Step Process

### Step 1: Generate Key Pair

```bash
sudo ./commander-cli util genkey --type ecc-p256 \
  --privkey <private_key.pem> \
  --pubkey <public_key.pem>
```

---

### Step 2: Sign Firmware

#### Bootloader

```bash
# Convert and sign
sudo ./commander-cli convert <bootloader.s37> \
  --secureboot \
  --keyfile <private_key.pem> \
  --verify <public_key.pem> \
  --outfile <signed_bootloader.s37>

# Create GBL
sudo ./commander-cli gbl create <signed_bootloader.gbl> \
  --bootloader <signed_bootloader.s37>
```

#### Application

```bash
# Convert and sign
sudo ./commander-cli convert <app.s37> \
  --secureboot \
  --keyfile <private_key.pem> \
  --verify <public_key.pem> \
  --outfile <signed_app.s37>

# Create GBL
sudo ./commander-cli gbl create <signed_app.gbl> \
  --bootloader <signed_app.s37>
```

---

### Step 3: Enable Secure Boot

```bash
# Install signing keys
sudo ./commander-cli security writekey \
  --command <public_key.pem> \
  --sign <public_key.pem>

# Generate configuration template
sudo ./commander-cli security genconfig \
  -o <user_configuration.json> --nostore

# (Edit JSON to enable Secure Boot)

# Write config
sudo ./commander-cli security writeconfig \
  --configfile <user_configuration.json>

# Confirm status
sudo ./commander-cli security status
```

Expected output:

```
Secure boot           : Enabled
Boot status           : 0x20 - OK
Command key installed : True
Sign key installed    : True
```

---

### Step 4: Flash Firmware

```bash
# Erase device (recommended before flashing)
sudo ./commander-cli security erasedevice

# Reset device
sudo ./commander-cli device reset

# Flash bootloader
sudo ./commander-cli flash <signed_bootloader.gbl>

# Flash application
sudo ./commander-cli flash <signed_app.gbl>
```

> Do **not** flash unsigned `.s37` firmware once Secure Boot is enabled—it will fail validation.

---

### Step 5: Verify Secure Boot Status

```bash
sudo ./commander-cli security status --trustzone
```

Expected:

```
Secure boot           : Enabled
Boot status           : 0x20 - OK
Command key installed : True
Sign key installed    : True
```

---

### Step 6: Optional - Unlock Debug Access

If debug access is locked:

```bash
sudo ./commander-cli security unlock \
  --cert <signed_access_certificate.pem> \
  --cert-signature <certificate_signature.pem> \
  --command-key <private_key.pem> \
  --nostore
```

> Requires properly signed certificate and command key.

---

## Diagnostics

### Check device connection

```bash
ls /dev/ttyACM*
lsusb
sudo ./commander-cli adapter probe
```

### Inspect firmware image

```bash
sudo ./commander-cli util appinfo <signed_app.gbl>
```

---

## Notes

* When cloning this project, update all file paths (e.g., `<private_key.pem>`, `<signed_app.gbl>`) according to your local environment.
* Refer to [UG162: Simplicity Commander Reference Guide](./ug162-simplicity-commander-reference-guide.pdf) for advanced usage.

