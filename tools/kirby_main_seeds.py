"""Address-only entry seeds for the static ARM9 main image.

The cartridge's low 0x02000000-0x02004000 stub executes before the
decoded boot block takes over, but the boot tracer does not reach all
of its branches. This bundle carries observed entry points only (no
game bytes); the bytes still come from the player's ROM.
"""

from __future__ import annotations

import base64
import struct
import zlib

_BLOB = (
    "eNoV1HFE338eB/DPdd/LdLPbJV3X/W636/L97bqum65L9zXdZPKVZDJJJkm6yUwyk0y6j5lJMplMJpMkX8kk+Uq+JkkymSST"
    "SZJMkq9kknzdY388+Hh/fN7v1+vp9Xkv/jIIl8j6VRBGeJAdhE10/DrIOvhNEB5z/XoQFlBFjDtUU8M9aukg8lvPxKmjngYa"
    "ecBWfhCeU/I7a7TyhD4GGSPBIqtssM0+h3wnuyAI84lSTg0NtNDKE55y5fdBWEyUEkopo5wKKqkiRjV3qSFOHQ3cp5FmWnhI"
    "K+108phn9PGBJIukuCAolCvZ5DLPAilW2WCLbfY4Is05F2SI/CEIbxLjLjXEaaCJp/TzjchPQZjHDW5STJRyKolRTQ1xHtJK"
    "B130MEDIS4YY5R2TJJhjnkVSrLHOBgeck+HKH4MwhwIKiVJGBVXEuEeceu7TRuSGd4zynnMyRP4UhEVUU0s9bTziLe9ZYYNt"
    "Dhm4aY1NIn8OwmsUUEETfbwiQYo9jjgjr0h+dDHEWyaYZYkDMmz9JQi/8JVd9jnkiDPOuSQoNgtEyCPKfRppopkWHtHFY57Q"
    "TQ9PeUYvfQwQMsQwI7xhlLeM8Y5xJphkimkSzDLHPAskWWSJFMussMo6n9hgk23S0SA85YJLMmT9bNbJ4Sq55JFPIcVEKaGU"
    "OA28ZoQx3jHOBFNMk2COeZKkWGOdT2ywxRd22OWYE9IEt9RGhGxyuMo1rpNLHvkUcoMiiolSRjmVVBHjDtXUcI96mmmhlXa6"
    "6eEZvTynnxeM8JZxJpkiwQwfmGOBJEuk+MgyK6yyxjobfGGHr+xyxAlpTrkk+KsciJBLHvkUE+UWJZRRTgWVxKgmTh2NdNBF"
    "N72EvOAln9lkmx122eeQbxxxzAlpTrkgQ1CiRiJkk8NNiqikgRY66KSLfl7wkkGGGSPBLHPMs0CKjyyzwirr7LHPIUeckOaM"
    "71xwSeZHXX9zv1FKGeVUUkWMO1RzlxpqiVNHPQ000kQnvfTxnH4GGWaEN4wyxjjvmWCOeRZIskiKZb5xxDEnnPGdcy7IEJTK"
    "mWyukMMtSrhNORVUcodqaqglTh0NNPKAJppp4SGtdPGEbnp4wSuGGOY1I4wzwSRTJJhhlnmSfGGHr+yyxz4HHHJEmgsyBH/X"
    "Hzlc5Rq55FNAIT9RShm3KaeHARIs8YnTH9+VmUOilFBFC2108pinPKefkEGGGGaUcSaYYoENttj7sfc/7E2Meppop5MuBvjA"
    "HAukWGadT2xy/bYeyaeQ6X/qgxlmmSPJIik+ssoa62yyzQ677HPAId9IE1SYBVpopY12Otml4F9y5QZFRLlFCWUMEPKK3ir/"
    "LENMk+Qz51yQIevf7gKymSHJCnkxZ9DBJFNMk2CRFVZZY50dSv+jBm5TTiV3qeEetdTxgCaaaeEhrbTRTgedPKKLx3TTwzN6"
    "6eM5/bxikGFeM8IbRnnPBFNMk2CGWT4wxzwLJFkixUeWWeUzm2yxzQ4HHHLEMSekOeWM75xzweWPM//3i/Drf7PC/wP1LoXm"
)


def seeds() -> list[tuple[int, str]]:
    raw = zlib.decompress(base64.b64decode(_BLOB))
    result: list[tuple[int, str]] = []
    for (value,) in struct.iter_unpack("<I", raw):
        thumb = bool(value & 0x80000000)
        result.append((value & 0x7FFFFFFF, "thumb" if thumb else "arm"))
    return result
