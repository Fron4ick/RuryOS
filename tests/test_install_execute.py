"""Tests for the dry-run storage command generator (§4.4, M03-T04/T05)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import install_execute as execute
import install_plan


def commands(steps):
    """Return the argv-style command strings only (write/copy steps excluded)."""
    return [step["command"] for step in steps if "command" in step]


class PartitionPathTests(unittest.TestCase):
    def test_sata_naming(self):
        self.assertEqual(execute.partition_path("/dev/sda", 3), "/dev/sda3")

    def test_nvme_naming(self):
        self.assertEqual(execute.partition_path("/dev/nvme0n1", 3), "/dev/nvme0n1p3")

    def test_install_mountpoint(self):
        self.assertEqual(execute.install_mountpoint("/"), "/mnt")
        self.assertEqual(execute.install_mountpoint("/home"), "/mnt/home")
        self.assertEqual(execute.install_mountpoint("/var/log"), "/mnt/var/log")
        self.assertEqual(execute.install_mountpoint("/", "/target"), "/target")


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.layout = install_plan.storage_layout(500 * 2**30)

    def test_layout_has_boot_and_root(self):
        types = [part["type"] for part in self.layout["partitions"]]
        self.assertIn("boot", types)
        self.assertIn("root", types)

    def test_sequence_contains_irreversible_operations(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        cmds = commands(steps)
        self.assertIn("sgdisk --zap-all /dev/sda", cmds)
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in cmds))
        self.assertTrue(any(c.startswith("mkfs.btrfs") for c in cmds))
        self.assertTrue(any(c.startswith("mkfs.vfat") for c in cmds))

    def test_subvolumes_created_and_mounted(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        cmds = commands(steps)
        self.assertIn("btrfs subvolume create /mnt/@home", cmds)
        self.assertIn("btrfs subvolume create /mnt/@snapshots", cmds)
        self.assertTrue(any(c.startswith("mount -o subvol=/@home,") and c.endswith(" /mnt/home") for c in cmds))
        self.assertIn("mkdir -p /mnt/boot", cmds)
        self.assertIn("mount /dev/sda1 /mnt/boot", cmds)

    def test_swap_adds_mkswap_and_swapon(self):
        layout = install_plan.storage_layout(500 * 2**30, swap_gib=16)
        steps = execute.sequence(layout, "/dev/sda")
        cmds = commands(steps)
        self.assertTrue(any(c.startswith("mkswap /dev/sda2") for c in cmds))
        self.assertTrue(any(c.startswith("swapon /dev/sda2") for c in cmds))

    def test_nvme_partition_paths(self):
        steps = execute.sequence(self.layout, "/dev/nvme0n1")
        cmds = commands(steps)
        self.assertTrue(any(c.startswith("cryptsetup luksFormat --type luks2 /dev/nvme0n1p2") for c in cmds))

    def test_irreversible_only_marks_destructive_steps(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        irrev = execute.irreversible(steps)
        cmds = commands(irrev)
        self.assertTrue(any(c.startswith("sgdisk --zap-all") for c in cmds))
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in cmds))
        self.assertFalse(any(c.startswith("cryptsetup open") for c in cmds))
        self.assertFalse(any(c.startswith("btrfs subvolume create") for c in cmds))
        self.assertFalse(any(c.startswith("pacstrap") for c in cmds))
        self.assertFalse(any(c.startswith("arch-chroot") for c in cmds))

    def test_render_marks_confirmation(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        text = execute.render(steps)
        self.assertIn("[confirm]", text)
        self.assertIn("sgdisk --zap-all /dev/sda", text)
        self.assertIn("write /mnt/etc/fstab", text)

    def test_dual_requires_extent(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", mode="dual")

    def test_rejects_relative_device(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "sda")

    def test_rejects_layout_without_root(self):
        bad = {"partitions": [{"type": "boot", "size_gib": 4}], "subvolumes": []}
        with self.assertRaises(ValueError):
            execute.sequence(bad, "/dev/sda")

    def test_second_mode_matches_clean(self):
        clean = execute.sequence(self.layout, "/dev/sda", mode="clean")
        second = execute.sequence(self.layout, "/dev/sda", mode="second")
        self.assertEqual(execute.render(clean), execute.render(second))

    def test_dual_preserves_existing_table(self):
        steps = execute.sequence(self.layout, "/dev/sda", mode="dual",
                                 extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                                 start_number=5)
        cmds = commands(steps)
        self.assertNotIn("sgdisk --zap-all /dev/sda", cmds)
        self.assertNotIn("sgdisk --clear /dev/sda", cmds)
        self.assertIn("sgdisk -n 5:2048:+8388608 -t 5:ef00 -c 5:EFI /dev/sda", cmds)

    def test_dual_uses_shifted_partition_numbers(self):
        steps = execute.sequence(self.layout, "/dev/sda", mode="dual",
                                 extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                                 start_number=5)
        cmds = commands(steps)
        self.assertTrue(any(c.startswith("cryptsetup luksFormat --type luks2 /dev/sda6") for c in cmds))
        self.assertTrue(any(c.startswith("mkfs.vfat -F 32 /dev/sda5") for c in cmds))

    def test_dual_rejects_non_positive_start(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", mode="dual",
                             extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                             start_number=0)


class FstabTests(unittest.TestCase):
    def setUp(self):
        self.layout = install_plan.storage_layout(500 * 2**30)

    def test_fstab_covers_all_subvolumes(self):
        lines = execute.fstab_lines(self.layout, "/dev/sda")
        mounts = {line.split()[1] for line in lines if "btrfs" in line}
        self.assertEqual(mounts, {s["mountpoint"] for s in self.layout["subvolumes"]})

    def test_fstab_boot_is_vfat(self):
        lines = execute.fstab_lines(self.layout, "/dev/sda")
        boot = [line for line in lines if "/boot" in line.split()[1]]
        self.assertEqual(len(boot), 1)
        self.assertIn("vfat", boot[0])

    def test_fstab_swap_when_swap_requested(self):
        layout = install_plan.storage_layout(500 * 2**30, swap_gib=16)
        lines = execute.fstab_lines(layout, "/dev/sda")
        self.assertTrue(any("swap" in line for line in lines))

    def test_fstab_passes_check_target_validator(self):
        import check_target
        text = execute.fstab_text(self.layout, "/dev/sda")
        self.assertEqual(check_target.check_fstab(text), [])


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.layout = install_plan.storage_layout(500 * 2**30)
        self.steps = execute.sequence(self.layout, "/dev/sda",
                                      install_root=self.tmp.name)
        self.calls = []

    def make_run(self):
        def run(argv):
            self.calls.append(argv)
        return run

    def test_skips_irreversible_without_confirm(self):
        results = execute.execute(self.steps, run=self.make_run())
        ran = [r for r in results if r["ran"]]
        skipped = [r for r in results if not r["ran"]]
        self.assertTrue(ran)
        self.assertTrue(skipped)
        self.assertTrue(all(r["skipped_reason"] == "requires confirmation" for r in skipped))
        self.assertTrue(all(not self.steps[i]["irreversible"] for i, r in enumerate(results) if r["ran"]))

    def test_confirm_allows_irreversible(self):
        results = execute.execute(self.steps, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(all(r["ran"] for r in results))
        self.assertEqual(len(self.calls), len(commands(self.steps)))

    def test_selective_confirm(self):
        results = execute.execute(self.steps, run=self.make_run(),
                                  confirm=lambda s: s.get("command", "").startswith("sgdisk"))
        ran_cmds = [r["command"] for r in results if r["ran"]]
        self.assertTrue(any(c.startswith("sgdisk") for c in ran_cmds))
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in
                            [r["command"] for r in results if not r["ran"]]))

    def test_runner_gets_arg_list(self):
        execute.execute(self.steps, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(self.calls)
        self.assertTrue(all(isinstance(argv, list) and argv for argv in self.calls))
        self.assertTrue(any("sgdisk" in argv[0] for argv in self.calls))


class StagedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.layout = install_plan.storage_layout(500 * 2**30)
        self.steps = execute.sequence(self.layout, "/dev/sda",
                                      install_root=self.tmp.name)
        self.calls = []
        import install_journal
        self.journal = install_journal.Journal.create(
            Path(self.tmp.name) / "journal.json", execute.journal_stages())

    def make_run(self):
        def run(argv):
            self.calls.append(argv)
        return run

    def test_stage_summary_covers_all_stages(self):
        totals = execute.stage_summary(self.steps)
        self.assertEqual(set(totals), set(execute.journal_stages()))
        self.assertEqual(totals["encrypt"], 2)
        self.assertGreaterEqual(totals["partition"], 4)
        self.assertEqual(totals["fstab"], 1)
        self.assertEqual(totals["pacstrap"], 1)
        self.assertGreaterEqual(totals["bootloader"], 9)

    def test_group_steps_are_contiguous_and_ordered(self):
        groups = execute.group_steps(self.steps)
        flattened = [step for _, group in groups for step in group]
        self.assertEqual(flattened, self.steps)
        for name, group in groups:
            self.assertTrue(all(step["stage"] == name for step in group))

    def test_journal_stages_have_dag(self):
        stages = execute.journal_stages()
        self.assertEqual(set(stages), {"partition", "encrypt", "filesystem", "subvolumes",
                                          "mount", "fstab", "pacstrap", "locale", "services",
                                          "snapper", "initramfs", "bootloader"})
        self.assertIn("partition", stages["encrypt"]["depends"])
        self.assertIn("subvolumes", stages["mount"]["depends"])
        self.assertEqual(stages["fstab"]["depends"], ["mount"])
        self.assertEqual(stages["pacstrap"]["depends"], ["fstab"])
        self.assertIn("initramfs", stages["bootloader"]["depends"])
        self.assertIn("snapper", stages["bootloader"]["depends"])
        self.assertIn("pacstrap", stages["locale"]["depends"])

    def test_run_staged_resumes_done_stage(self):
        self.journal.set("partition", "DONE")
        results = execute.run_staged(self.steps, self.journal, run=self.make_run(), confirm=lambda s: True)
        skipped = [r for r in results if r["skipped_reason"] == "already done"]
        self.assertTrue(skipped)
        self.assertTrue(all(r["command"].startswith("sgdisk") for r in skipped))

    def test_run_staged_fails_without_confirm(self):
        results = execute.run_staged(self.steps, self.journal, run=self.make_run())
        self.assertEqual(self.journal.data["stages"]["partition"]["status"], "FAILED")
        self.assertFalse(any(r["ran"] for r in results))
        self.assertEqual(self.journal.data["stages"]["bootloader"]["status"], "PENDING")

    def test_run_staged_completes_all_stages(self):
        results = execute.run_staged(self.steps, self.journal, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(all(r["ran"] for r in results))
        self.assertEqual(len(self.calls), len(commands(self.steps)))
        for name in execute.journal_stages():
            self.assertEqual(self.journal.data["stages"][name]["status"], "DONE")


class PackageListTests(unittest.TestCase):
    def test_base_packages_contain_required_components(self):
        packages = execute.base_packages()
        for name in ("base", "base-devel", "linux-cachyos", "linux-cachyos-lts",
                     "linux-firmware", "amd-ucode", "nvidia-open", "btrfs-progs",
                     "cryptsetup", "networkmanager", "efibootmgr", "limine", "snapper",
                     "snap-pac", "cachyos-snapper-support", "sudo", "fish", "vim", "git"):
            self.assertIn(name, packages)
        self.assertEqual(packages, sorted(packages))
        self.assertEqual(len(packages), len(set(packages)))

    def test_base_packages_include_storage_and_format_tools(self):
        packages = execute.base_packages()
        for name in ("exfatprogs", "dosfstools", "mtools", "xfsprogs", "udftools",
                     "lvm2", "cdrtools", "libarchive", "7zip", "unrar", "imagemagick",
                     "libheif", "libjxl", "poppler", "djvulibre", "pandoc-cli",
                     "perl-image-exiftool", "gst-plugins-good"):
            self.assertIn(name, packages)

    def test_base_packages_gpu_and_profile(self):
        self.assertIn("nvidia", execute.base_packages(gpu="nvidia"))
        self.assertNotIn("nvidia-open", execute.base_packages(gpu="nvidia"))
        self.assertEqual(execute.base_packages("developer"),
                         execute.base_packages("workstation"))
        with self.assertRaises(ValueError):
            execute.base_packages(profile="server")
        with self.assertRaises(ValueError):
            execute.base_packages(gpu="nouveau")


class NewStageTests(unittest.TestCase):
    def setUp(self):
        self.layout = install_plan.storage_layout(500 * 2**30)

    def test_stage_order_across_all_modes(self):
        modes = (("clean", {}), ("second", {}),
                 ("dual", {"extent": {"first_sector": 2048, "sector_count": 100 * 2097152},
                           "start_number": 5}))
        for mode, kwargs in modes:
            steps = execute.sequence(self.layout, "/dev/sda", mode=mode, **kwargs)
            stages = [name for name, _ in execute.group_steps(steps)]
            for before, after in (("partition", "encrypt"), ("mount", "fstab"),
                                  ("fstab", "pacstrap"), ("pacstrap", "locale"),
                                  ("pacstrap", "snapper"), ("pacstrap", "initramfs"),
                                  ("snapper", "bootloader"), ("initramfs", "bootloader")):
                self.assertLess(stages.index(before), stages.index(after), mode)
            for name in ("fstab", "pacstrap", "locale", "services", "snapper",
                         "initramfs", "bootloader"):
                self.assertIn(name, stages, mode)

    def test_fstab_write_step(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        fstab = [s for s in steps if s["stage"] == "fstab"]
        self.assertEqual(len(fstab), 1)
        step = fstab[0]
        self.assertEqual(step["write"], "/mnt/etc/fstab")
        self.assertEqual(step["text"], execute.fstab_text(self.layout, "/dev/sda") + "\n")
        self.assertFalse(step["irreversible"])

    def test_pacstrap_step(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        pac = [s for s in steps if s["stage"] == "pacstrap"]
        self.assertEqual(len(pac), 1)
        command = pac[0]["command"]
        self.assertTrue(command.startswith("pacstrap -K /mnt "))
        for name in ("linux-cachyos ", "linux-cachyos-lts ", "limine ", "snapper "):
            self.assertIn(name, command)
        self.assertFalse(pac[0]["irreversible"])

    def test_default_limine_text(self):
        text = execute.default_limine_text(
            self.layout, "11111111-1111-1111-1111-111111111111")
        self.assertIn('ESP_PATH="/boot"', text)
        self.assertIn('KERNEL_CMDLINE[default]="', text)
        self.assertIn("rd.luks.name=11111111-1111-1111-1111-111111111111=cryptroot", text)
        self.assertIn("root=/dev/mapper/cryptroot", text)
        self.assertIn("rootflags=subvol=/@", text)
        self.assertIn('BOOT_ORDER="*, *lts, *fallback, Snapshots"', text)

    def test_default_limine_placeholders_and_swap(self):
        text = execute.default_limine_text(self.layout)
        self.assertIn("rd.luks.name=<LUKS_UUID>=cryptroot", text)
        self.assertNotIn("resume=", text)
        layout = install_plan.storage_layout(500 * 2**30, swap_gib=16)
        text = execute.default_limine_text(
            layout, swap_uuid="22222222-2222-2222-2222-222222222222")
        self.assertIn("resume=UUID=22222222-2222-2222-2222-222222222222", text)

    def test_limine_skeleton_step(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        conf = [s for s in steps if s.get("write") == "/mnt/boot/limine.conf"]
        self.assertEqual(len(conf), 1)
        self.assertIn("timeout: ", conf[0]["text"])
        self.assertIn("/CachyOS", conf[0]["text"])
        self.assertIn("machine-id=private-ID", conf[0]["text"])
        self.assertNotIn("//linux-cachyos", conf[0]["text"])

    def test_bootloader_steps(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        cmds = set(commands(steps))
        self.assertIn("cp /mnt/usr/share/limine/BOOTX64.EFI /mnt/boot/EFI/BOOT/BOOTX64.EFI", cmds)
        self.assertIn("arch-chroot /mnt mkinitcpio -P", cmds)
        self.assertTrue(any("limine_snapper_sync.py --write --root /mnt --boot /mnt/boot" in c
                            for c in cmds))
        hook = [s for s in steps if s.get("write") == "/mnt/etc/pacman.d/hooks/99-rury-limine-sync.hook"]
        self.assertEqual(len(hook), 1)
        self.assertIn("Exec = /usr/bin/python3 -I /usr/local/libexec/limine_snapper_sync.py --write",
                      hook[0]["text"])
        copied = [s for s in steps if "copy" in s]
        self.assertEqual(len(copied), 1)
        self.assertEqual(copied[0]["copy"][1], "/mnt/usr/local/libexec/limine_snapper_sync.py")
        self.assertTrue(Path(copied[0]["copy"][0]).is_file())
        service = [s for s in steps if s.get("write") == "/mnt/etc/systemd/system/rury-limine-sync.service"]
        self.assertEqual(len(service), 1)

    def test_mkinitcpio_hook_step(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        sed = [s for s in steps if s["stage"] == "initramfs" and s.get("command", "").startswith("sed ")]
        self.assertEqual(len(sed), 1)
        self.assertIn("sd-encrypt", sed[0]["command"])
        self.assertIn("filesystems", sed[0]["command"])
        self.assertIn("microcode", sed[0]["command"])

    def test_locale_and_hostname_steps(self):
        steps = execute.sequence(self.layout, "/dev/sda", hostname="rury-test")
        writes = {s["write"]: s for s in steps if "write" in s}
        self.assertEqual(writes["/mnt/etc/locale.gen"]["text"],
                         "en_US.UTF-8 UTF-8\nru_RU.UTF-8 UTF-8\n")
        self.assertEqual(writes["/mnt/etc/hostname"]["text"], "rury-test\n")

    def test_install_root_parameter(self):
        steps = execute.sequence(self.layout, "/dev/sda", install_root="/target")
        self.assertTrue(any(s.get("write") == "/target/etc/fstab" for s in steps))
        self.assertTrue(any(c.startswith("pacstrap -K /target ") for c in commands(steps)))
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", install_root="mnt")

    def test_invalid_packages_rejected(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", packages=[])
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", packages=["base", 42])


class WriteCopyExecutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.layout = install_plan.storage_layout(500 * 2**30)
        self.calls = []

    def make_run(self):
        def run(argv):
            self.calls.append(argv)
        return run

    def test_write_step_creates_file(self):
        steps = execute.sequence(self.layout, "/dev/sda", install_root=self.tmp.name)
        results = execute.execute(steps, run=self.make_run(), confirm=lambda s: True)
        written = Path(self.tmp.name) / "etc/fstab"
        self.assertTrue(written.is_file())
        self.assertEqual(written.read_text(encoding="utf-8"),
                         execute.fstab_text(self.layout, "/dev/sda") + "\n")
        fstab_result = next(r for r in results if r["command"] == "write " + str(written))
        self.assertTrue(fstab_result["ran"])

    def test_copy_step_copies_module(self):
        steps = execute.sequence(self.layout, "/dev/sda", install_root=self.tmp.name)
        results = execute.execute(steps, run=self.make_run(), confirm=lambda s: True)
        copied = Path(self.tmp.name) / "usr/local/libexec/limine_snapper_sync.py"
        self.assertTrue(copied.is_file())
        self.assertIn("def sync(", copied.read_text(encoding="utf-8"))
        copy_results = [r for r in results if r["command"].startswith("copy ")]
        self.assertTrue(copy_results and all(r["ran"] for r in copy_results))

    def test_run_staged_handles_write_and_copy(self):
        import install_journal
        steps = execute.sequence(self.layout, "/dev/sda", install_root=self.tmp.name)
        journal = install_journal.Journal.create(Path(self.tmp.name) / "journal.json",
                                                 execute.journal_stages())
        results = execute.run_staged(steps, journal, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(all(r["ran"] for r in results))
        for name in execute.journal_stages():
            self.assertEqual(journal.data["stages"][name]["status"], "DONE")
        self.assertTrue((Path(self.tmp.name) / "boot/limine.conf").is_file())


if __name__ == "__main__":
    unittest.main()
