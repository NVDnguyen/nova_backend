import subprocess
from pathlib import Path
import os
import tempfile
import shutil
from typing import Optional
import re
import serial
import time
class SilabsCommander:
    def __init__(self):
        script_dir = Path(__file__).parent.resolve()
        self.commander = script_dir / "commander-cli" / "commander-cli"
        if not self.commander.exists():
            raise FileNotFoundError(f"Commander CLI not found at: {self.commander}")
        if not self.commander.is_file() or not os.access(self.commander, os.X_OK):
            raise ValueError(f"Invalid commander path: {self.commander}")

        self.private_key = script_dir / "keys" / "private_key.pem"
        self.public_key = script_dir / "keys" / "public_key.pem"
        if not self.private_key.exists() or not self.public_key.exists():
            raise FileNotFoundError("Missing private/public key for signing.")

    def run_command(self, cmd: list) -> str:
        try:
            result = subprocess.run(
                cmd,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"[ERROR] Command failed:\n{e.stderr.strip()}")
        
    def reset(self) -> str:
        return self.run_command(["sudo", str(self.commander), "device", "reset"])

    def probe_adapter(self) -> str:
        return self.run_command(["sudo", str(self.commander), "adapter", "probe"])
    
    def parse_probe_output(self, probe_output: str) -> Optional[str]:
        """
        Parse the probe output to extract the VCOM port.
        Returns the port (e.g., 'ttyACM0') or None if not found.
        """
        match = re.search(r"VCOM Port\s*:\s*(\w+)", probe_output)
        if match:
            return match.group(1)
        return None
    
    def verify(self, port: str, timeout: int = 10) -> bool:
        """
        Verify if the device on the specified port responds within the timeout period.
        Returns True if data is received, False otherwise.
        """
        try:
            with serial.Serial(f"/dev/{port}", baudrate=115200, timeout=1) as ser:
                start_time = time.time()
                while time.time() - start_time < timeout:
                    if ser.in_waiting > 0:
                        data = ser.read(ser.in_waiting).decode(errors='ignore')
                        print(f"[✓] Received data: {data}")
                        return True
                    time.sleep(0.1)  
                print(f"[!] No data received on port /dev/{port} within {timeout} seconds.")
                return False
        except serial.SerialException as e:
            print(f"[ERROR] Failed to open port /dev/{port}: {e}")
            return False
        
    def convert_and_sign(self, input_s37: Path, signed_s37: Path):
        return self.run_command([
            "sudo", str(self.commander), "convert", str(input_s37),
            "--secureboot",
            "--keyfile", str(self.private_key),
            "--verify", str(self.public_key),
            "--outfile", str(signed_s37)
        ])

    def create_gbl(self, signed_s37: Path, output_gbl: Path):
        return self.run_command([
            "sudo", str(self.commander), "gbl", "create", str(output_gbl),
            "--app", str(signed_s37)
        ])

    def flash_gbl(self, gbl_file: Path, device: Optional[str] = None) -> str:
        cmd = ["sudo", str(self.commander), "flash", str(gbl_file)]
        if device:
            cmd.extend(["--device", device])
        return self.run_command(cmd)

    def flash_signed_from_s37(self, input_file: str, device: Optional[str] = None):
        s37_path = Path(input_file).resolve()
        if not s37_path.exists() or s37_path.suffix != ".s37":
            raise ValueError(f"[ERROR] Input file must be a .s37 file: {s37_path}")

        # Create temporary folder for signed output
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            signed_s37 = tmp_path / f"{s37_path.stem}_signed.s37"
            gbl_file = tmp_path / f"{s37_path.stem}.gbl"

            print("[*] Signing firmware...")
            self.convert_and_sign(s37_path, signed_s37)

            print("[*] Creating .gbl file...")
            self.create_gbl(signed_s37, gbl_file)

            print("[*] Flashing signed firmware...")
            result = self.flash_gbl(gbl_file, device)
            print("[✓] Flash complete!")
            return result

if __name__ == "__main__":
    commander = SilabsCommander()

    print("[*] Probing adapter...\n")
    result = commander.probe_adapter()
    
    print(commander.parse_probe_output(result))
    print(commander.verify(commander.parse_probe_output(result)))
    # /home/pi/icc-25-nova/projects/nova_manager/silabs_cli/firmwares/NOVA_Checkout_Gate_BLE.s37
    try:
        result = commander.flash_signed_from_s37("/home/pi/icc-25-nova/projects/nova_manager/silabs_cli/firmwares/NOVA_Checkout_Gate_BLE.s37")
        print(result)
    except Exception as e:
        print(str(e))
