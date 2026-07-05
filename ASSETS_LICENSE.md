# Asset licensing and provenance

The CARLA source code is released under the MIT License. This license applies
to the software source code only.

Documentation and original article-related or supporting materials may be
distributed under the Creative Commons Attribution 4.0 International License
(CC BY 4.0), unless otherwise stated.

## Example project images

The public distribution includes demonstration images created during the
design and documentation of CARLA for the example projects "Washing Hands
Routine" and "Visit to the Park".

These images illustrate the CARLA workflow and do not depict real CARLA users,
patients, or clinical sessions. No personal or clinical session data are
included in the example projects.

The photographs are original works by the author, show no identifiable people,
and are authorized for public distribution under CC BY 4.0.

## ARASAAC integration

CARLA can optionally search for and download pictograms from ARASAAC at runtime
through its online resources and API. ARASAAC pictograms are not redistributed as part
of this repository. Dynamically downloaded pictograms and cache files are
runtime data and are excluded from the public source distribution.

Downloaded ARASAAC pictograms remain subject to ARASAAC's own license terms.
CARLA's MIT License and the CC BY 4.0 terms for original CARLA materials do not
apply to ARASAAC pictograms or to other third-party resources downloaded by
users.

Attribution:

- Author of pictograms: Sergio Palao.
- Source: [ARASAAC](https://www.arasaac.org).
- Owner: Gobierno de Aragón (Spain).
- License: Creative Commons BY-NC-SA.

## Third-party assets

The license and redistribution permission of every third-party image,
pictogram, icon, audio file, branding element, or other asset must be verified
before publication or incorporation into a distributed CARLA project.

The MIT License for CARLA source code and the CC BY 4.0 terms for original
CARLA materials do not automatically apply to ARASAAC resources, third-party
assets, recorded audio, generated images, or user-created project materials.

Runtime or personal recordings in `carla_data/audio/recordings/` are private
data and must never be included in a public release.

No example audio files are redistributed in this release. Runtime recordings
are excluded from the public source distribution.

## Asset inventory

| Location | Asset category | License or status | Publication action |
|---|---|---|---|
| `README.md`, `ARCHITECTURE.md`, and original CARLA documentation | Original documentation | CC BY 4.0 unless otherwise stated | Include attribution and license notice |
| Original supporting materials created specifically for CARLA | Original CARLA materials | CC BY 4.0 unless otherwise stated | Confirm authorship before marking as original |
| `carla.ico`, `carla.png` | Original CARLA branding derived from public-domain source material | CC BY 4.0 | Included in public release |
| `carla_data/assets/icons/` | CARLA interface icons derived from public-domain or author-created materials | CC BY 4.0 | Included in public release |
| `carla_data/projects/WASHING_HANDS_ROUTINE_assets/images/` | Original non-clinical demonstration photographs | CC BY 4.0 | Author-created photographs; no identifiable people; included in public release |
| `carla_data/projects/VISIT_TO_THE PARK_assets/images/` | Original non-clinical demonstration photographs | CC BY 4.0 | Author-created photographs; no identifiable people; included in public release |
| Optional ARASAAC pictograms downloaded by users (not included in this repository) | Third-party runtime resources | Creative Commons BY-NC-SA; ARASAAC terms apply | Preserve official attribution and do not relicense as MIT or CC BY 4.0 |
| `carla_data/audio/recordings/` | Runtime or personal recordings | Private runtime data; excluded from publication | Never include in a public release |
