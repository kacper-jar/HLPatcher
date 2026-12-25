---
description: Undo HLPatcher's changes by restoring a backup, verifying game files in Steam or reinstalling the game.
---

# Removing Patches

If you need to remove the HLPatcher modifications and restore your original game installations, you have three options.

## Option 1: Restore from Backup (Recommended)

If you chose to create a backup during patching, you can easily restore any game to its original state:

1. Navigate to your **Documents** folder.
2. Look for a folder or `.zip` file with the game's name and the backup date (e.g. `GoldSrc (Half-Life) backup (YYYY-MM-DD)`).
3. If it's a `.zip`, double-click it to unpack it.
4. Delete the current patched game folder from your Steam library.
5. Copy the backup folder (or the one you just unpacked) back to its original location.
6. Rename it back to the original folder name if needed (e.g. `Half-Life`, `Portal`, `Half-Life 2`).

## Option 2: Verify Game Files through Steam

If you didn't create a backup or prefer using Steam's built-in verification:

1. Open **Steam** and go to your **Library**.
2. Right-click the game you want to restore.
3. Select **Properties** from the context menu.
4. Go to the **Installed Files** tab.
5. Click **Verify integrity of game files**.
6. Steam will automatically download and restore any modified or missing files.

!!! note
    You have to verify each game separately. These games share a folder, so verifying one can also undo the patches on the others:

    - `Half-Life`: Half-Life, Opposing Force, Blue Shift, Deathmatch Classic and Counter-Strike
    - `Half-Life 2`: Half-Life 2, Lost Coast, Episode One, Episode Two and Half-Life: Source

## Option 3: Complete Removal

For a completely clean slate:

1. Uninstall the game through **Steam**.
2. Manually delete the game's installation folder from your Steam library to remove any leftover files. This also deletes any other games in that folder.
3. Reinstall the games through **Steam**.

This ensures all patched files and modifications are completely removed from your system.
