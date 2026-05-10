# Arms Trade Tycoon: Tanks - Mod Launcher

A simple Windows launcher to enable, apply, restore, and launch custom mods for **Arms Trade Tycoon: Tanks**.

Default game path:

```text
D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks
```

This path can be changed directly in the launcher interface. Once saved, it is stored in `launcher_config.json`.

## Launching The Launcher

From this folder, you can double-click:

```text
launch_launcher.bat
```

This `.bat` file uses a local portable Python runtime in `runtime\python`. If that runtime does not exist yet, it automatically downloads it from python.org on first launch, then starts the launcher.

On startup, the launcher:

- loads the game path from `launcher_config.json`;
- lets you change the game path with the **Dossier** field, the **Parcourir** button, or the **Sauvegarder** button;
- checks that the game folder exists;
- creates `Mods` and `Backup` inside the game folder if needed;
- automatically searches for the main `.exe` file;
- lists the mods found in the selected game folder's `Mods` directory;
- reloads the checked mods from `launcher_config.json`.

## Changing The Game Path

1. Open the launcher.
2. In the **Jeu** section, edit the **Dossier** field or click **Parcourir**.
3. Select the game's root folder, for example:

```text
D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks
```

4. Click **Sauvegarder**.

The path is saved in `launcher_config.json`. On the next launch, the launcher will automatically reuse that path.

The selected folder must exist. If the path is wrong, the launcher shows an error and does not save it.

## Creating A Mod

Each mod must have its own folder inside:

```text
<selected game folder>\Mods
```

Expected structure:

```text
Mods
|-- MyMod1
|   |-- mod.json
|   `-- files
|       `-- files to copy into the game
`-- MyMod2
    |-- mod.json
    `-- files
        `-- files to copy into the game
```

Example `mod.json`:

```json
{
  "name": "Mod name",
  "version": "1.0",
  "author": "Author",
  "description": "Short mod description"
}
```

Every file placed inside `files` is copied into the game root folder while preserving its folder structure.

Example:

```text
MyMod1
`-- files
    `-- ArmsTradeTycoonTanks_Data
        `-- custom_file.txt
```

will be copied to:

```text
<selected game folder>\ArmsTradeTycoonTanks_Data\custom_file.txt
```

A dummy mod is provided in `ExampleMod`. To try it, copy the `ExampleMod` folder into the game's `Mods` folder, then refresh the launcher.

## Applying Mods

1. Check the mods you want to enable.
2. Click **Appliquer les mods**.

Before each apply, the launcher first restores the files tracked by the previous apply, then copies the files from the currently checked mods.

If multiple active mods modify the same file, the last mod processed in alphabetical folder order wins.

## Launching The Game

Click **Lancer le jeu**.

The launcher first applies the active mods, saves the selection in `launcher_config.json`, then starts the detected executable.

To test the game without any mods, click **Lancer sans mods**. The launcher first restores the original files from `Backup`, then launches the game without applying the checked mods. The selection remains visible in the interface so you can test with mods again afterward.

## Restoring Original Files

Click **Restaurer originaux**.

The launcher uses:

```text
<selected game folder>\Backup
```

It restores the saved original files and removes files that were only added by mods tracked in the backup manifest.

## Created Files

Inside this project folder:

- `launcher.py`: Tkinter application;
- `launch_launcher.bat`: double-click launcher that starts the app;
- `bootstrap_python.ps1`: downloads the local portable Python runtime if needed;
- `runtime\python`: portable Python created automatically on first `.bat` launch;
- `launcher_config.json`: local configuration created automatically, containing the game path and checked mods;
- `launcher.log`: diagnostic log created automatically;
- `last_applied_files.txt`: report created after each mod apply;
- `unity_logs_found.txt`: list of Unity logs found when you click **Logs Unity**;
- `README.md`: this guide;
- `ExampleMod`: dummy mod.

Inside the game folder:

- `Mods`: mods installed by the user;
- `Backup`: backups of replaced original files and the restore manifest.

## System Limits

- The launcher copies files; it does not patch the game's proprietary archives.
- Mod conflicts are not resolved automatically.
- Mods must stay inside the `Mods` folder, with a valid `mod.json` and a `files` folder.
- Symbolic links inside mods are rejected.
- After a game update, if the original files changed, it may be safer to restore the originals, verify the game files through Steam, then delete the old `Backup` folder before applying mods again.
- The launcher does not permanently delete original game files: before overwriting an existing file, it creates a backup in `Backup`.

## Unity Crash Diagnostics

If a Unity window or process appears just before the game closes, it is usually `UnityCrashHandler`, Unity's crash reporter. It is not necessarily security or anti-cheat: most of the time, the game crashed after loading an incompatible file.

To isolate the problem:

1. Click **Lancer sans mods**. If the game works, the crash probably comes from the applied mod.
2. Enable only one mod and click **Lancer le jeu**.
3. If it crashes, open **Rapport apply** and check the copied files in `last_applied_files.txt`.
4. If the launcher warns about `.dll`, `.bundle`, `.assets`, `resources.assets`, `globalgamemanagers`, `GameAssembly.dll`, or `UnityPlayer.dll`, that file must match the current game version exactly.
5. Click **Logs Unity** to open the recent Unity `Player.log`. The launcher also creates `unity_logs_found.txt`.
6. Check `launcher.log` to see which executable was started, which mods were active, and whether the game process closed quickly.
7. If the game crashes even without mods, restore the original files, then use Steam to verify the integrity of the game files.

In the case shown in the screenshot, where the Unity splash screen appears and a Unity 2022 window stays open for 15 to 20 seconds, the most likely scenario is a crash while loading a modded asset or DLL. If the vanilla test works, it confirms that the launcher is starting the correct executable.

