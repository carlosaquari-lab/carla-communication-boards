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

Their authorship, method of creation, and permission for redistribution must
still be confirmed before publication. They are covered only by the license or
status established for those specific images, not automatically by the MIT
License or CARLA's CC BY 4.0 terms.

## ARASAAC resources

CARLA may allow users to search for, download, or incorporate ARASAAC
pictograms into projects. ARASAAC pictograms are third-party resources. They
are not part of the CARLA source code and are not distributed under the MIT
License or under CARLA's CC BY 4.0 terms.

Pictograms author: Sergio Palao. Origin: ARASAAC
(http://www.arasaac.org). License: CC (BY-NC-SA). Owner: Government of Aragon
(Spain).

The pictographic symbols used are the property of the Government of Aragon and
have been created by Sergio Palao for ARASAAC (http://www.arasaac.org), which
distributes them under a Creative Commons BY-NC-SA license.

Users and distributors must comply with the ARASAAC license, attribution,
non-commercial-use, and share-alike requirements. Dynamically downloaded
ARASAAC cache files are runtime data and are excluded from the public source
distribution.

## Third-party assets

The license and redistribution permission of every third-party image,
pictogram, icon, audio file, branding element, or other asset must be verified
before publication or incorporation into a distributed CARLA project.

The MIT License for CARLA source code and the CC BY 4.0 terms for original
CARLA materials do not automatically apply to ARASAAC resources, third-party
assets, recorded audio, generated images, or user-created project materials.

Runtime or personal recordings in `carla_data/audio/recordings/` are private
data and must never be included in a public release.

## Asset inventory

| Location | Asset category | License or status | Publication action |
|---|---|---|---|
| `README.md`, `ARCHITECTURE.md`, and original CARLA documentation | Original documentation | CC BY 4.0 unless otherwise stated | Include attribution and license notice |
| Original supporting materials created specifically for CARLA | Original CARLA materials | CC BY 4.0 unless otherwise stated | Confirm authorship before marking as original |
| `carla.ico`, `carla.png` | CARLA branding | Pending verification | Confirm creator, ownership, and permitted license |
| `carla_data/assets/icons/` | Interface icons | Pending verification | Record creator, source, and redistribution permission for each icon set |
| `carla_data/projects/WASHING_HANDS_ROUTINE_assets/images/` | Non-clinical demonstration images | Pending final authorship and redistribution verification | Confirm creator, creation method, and publication permission |
| `carla_data/projects/VISIT_TO_THE PARK_assets/images/` | Non-clinical demonstration images | Pending final authorship and redistribution verification | Confirm creator, creation method, and publication permission |
| ARASAAC pictograms downloaded or incorporated by users | Third-party pictograms | Creative Commons BY-NC-SA; ARASAAC terms apply | Preserve official attribution and do not relicense as MIT or CC BY 4.0 |
| `carla_data/audio/recordings/` | Runtime or personal recordings | Private runtime data; excluded from publication | Never include in a public release |

## Pending verification

The following asset groups remain blocked for public redistribution until
their provenance and permissions are confirmed:

- CARLA branding files: `carla.ico` and `carla.png`.
- Interface icons in `carla_data/assets/icons/`.
- Demonstration images in the two included example projects.

Assets whose provenance or redistribution permission cannot be confirmed must
be removed or replaced before publication.
