# AC9 Cloth Sim

[日本語](README.md)

A Blender add-on for importing and editing garment patterns, sewing them together and dressing an avatar.
Edit a pattern, dress the avatar again, and check how the cloth settles with a physics simulation.

**[User guide (English)](https://openfashion-labs.github.io/ac9_cloth_sim/) · [説明書（日本語）](https://openfashion-labs.github.io/ac9_cloth_sim/ja/)**

## Requirements and development status

Windows 64-bit / Blender 5.2 / NVIDIA GeForce RTX 20, 30, 40 or 50 series.
See the user guide for detailed requirements and the scope of GPU verification.

This is alpha software. Features and controls may change. Saved .blend files may not open in a later version.

## Installation

**[Open the Extensions installation page](https://openfashion-labs.github.io/ac9_cloth_sim/extensions/preview/)**

Open the installation page and drag its main installation button into Blender to install the add-on.
Add Newton, needed for simulation, from the add-on preferences.
When the compatible Newton version stays the same, add-on updates reuse it without downloading the large components again.

See the [installation guide](https://openfashion-labs.github.io/ac9_cloth_sim/install/) for the steps.

<details>
<summary>Manual installation with the all-in-one ZIP</summary>

Download the all-in-one ZIP from the [installation page](https://openfashion-labs.github.io/ac9_cloth_sim/extensions/preview/) and use Blender's **Install from Disk…** without extracting it.
It includes Newton. This also updates an existing ZIP installation. Restart Blender after updating.
See the user guide for installation steps.

</details>

## Help

See the user guide for usage and troubleshooting. Report bugs through [Issues](https://github.com/openfashion-labs/ac9_cloth_sim/issues).

## License

The add-on itself is free, including commercial use, under [GPL-3.0-or-later](LICENSE). Copyright (C) 2026 OpenFashion.
Modified Newton components use [Apache-2.0](solver/newton_patch/LICENSE) ([NOTICE](solver/newton_patch/NOTICE)).
Third-party components retain their respective terms; see [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
The bundled avatar is [CC0 1.0](avatar_LICENSE.txt).
