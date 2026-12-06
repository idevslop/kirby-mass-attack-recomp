"""Address-only entry seeds for ARM9 overlays (static + decoded).

Generated from generation-qualified captured pages; contains no game
bytes. Overlays share a load base, so the generator uses the build's
captured-page SHA qualification to attribute each seed.
"""

from __future__ import annotations

import base64
import struct
import zlib

_BLOBS = {
    0: (
        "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"
        "FA=="
    ),
    1: (
        "eNoV0kFkmwEYBuCqmpnJoWqqKibr0j9Z7RBRMzUxEztE9bBDxA7TY1VMTA5VMb8dJqamqmqqqqomJoeqiKmImpocepgdZmam"
        "Zqamh4mYHmpPD8/x5fO+349YEP7hHwM3gnCYKR6Q4xElKiyxwR6f+MroWBDG6NLjjHP6bwbhJa4QYZBrjBAlxhgBSVKkmSRD"
        "lhkKzDJPkRJlFqhQ5RVLLLPKGm/YYIu31HhHnV0avKfFBw7pcETv4vZ4EA4xTJTrTDDJXe5TYI4iT1lmnR1q1NmlzSEf6XDE"
        "Z77wnZ/84jddzukbD8LLXCVKjCRp7pAhR54nlChTocoKq6yzwSZbbFOnQZMWbTocc8IpPQYCG5FmigwVQqpscsApkYSNGSVO"
        "khRZpikwyxzPKLPAIhWec5zUASec8pcuPc44p/+WnyLCIEOMMEqUGHGSTHCbFGnu8ZAc08yQ5zHzFClRZpEKL3nNCtvsUGOP"
        "Bk32adHmgBdZuQvjiXCfb/QFiTDPGk3+A1yoIEA="
    ),
    2: (
        "eNprCNJs2gHEH4DYJFizqQKIAVTYB8g="
    ),
    3: (
        "eNpbIafZdAaIPwAxj7xmEwAzYwWW"
    ),
    4: (
        "eNpz4dZu2gLEF4D4CxB78Gg39QDxAyBW4dVuygHiG0D8B4ht+LSbaoB4ARCfAeIXQMzDr92kAcQFQDwBiA8A8RUgVhHQbnIA"
        "4hwg7gBiAOoWIPc="
    ),
    5: (
        "eNol1XFE3WsAx+EcuWauzGSSzExmOtuVJJnkSCaTZDJJ0trZbmtnLZnMJHklmUwmM5NjJjOTTJLsZpIkySQzSZI5ZpJJMjPJ"
        "feb3x+Pz/b29dZyzqazWeCyrNR5OkMNp8jnPBYoooYyr1NPoe5q0hSQddBEYZIRRXvKaCab4wEdW2GSXA35y/Of1b3ptLlJ8"
        "Mx4jXKGSKq5RRxNJUnTz0N1HGhiwn+kkS3ziC5tk2GWfY0rb4qGcSqq4Si0NtNBGJz0M8ISnjLTFY6P6gjTjvGOSGT6yxAqr"
        "7m7pV/bsH5p1Kx6yOXErHsvRMxRwngsUUUw5VVS7V6cN3KCJFpJ00E0PffS7O6hPeM4Yad4wyRTT7swyFwnzuqCLusyqvabr"
        "usmWva07muF7JOzpPgf2of7S4z/vLem9cSoZj53WfArscxRykSJnxZTa5ZFwhQq7UhNapdVaQy31NERCoxKatZUk7ZGQUkIP"
        "j+n13M8AQ5EwrIQRHY2EF0oY07S+0nHeRsKEvmfKntYZndU5PtrzuqCLusxqJKwp4bNusG1/JWPv6RGx2/Fwktzb8RghT/O1"
        "QM9RyEUu8Y/zYi2lzC7XCirthFZTQ53nem3SFF024ZESeum3gw7oEMOMMMoLxngVCeP6lgneM+VsWmeZY55Flpwv64qu6hqf"
        "I2FDtyJhR79qRr+zb//So0j46048/H0nHjulZ8jnAkWUOq/QShJUUe2MUKOEa9TahDrqbcJ1GuxGmuxmbSVJOym66PG1PgYZ"
        "8jzMqD2mr3Vc3zJhv9dpZuwPzNmLLLPKGhtssUOG7+y6e6g/9TdH9rFm/RuPZUfCKSXkah75doGe1XNayAX7khZTYpdqmZZr"
        "RSQktJoarnmu1fpIaNDGSGjWFm3VJO2RkNIuuu2H+ohe+hlgxPmYpnWKGeY8L+oyn1jns7MvuqE7kfCNXfY9H/Lbzmn394jc"
        "du9Zz2mRFlNGwnOVXqPWrue63cANGj0300635yGGbcJLXjPBDAssscKaO190kwOOKbjr7xKXKKGcBDVcp/Guz05baKODHnp5"
        "yjOe85I0r9yf1BnmWGCNb+zygwOO3CNkd/j9QA55FHT499cyGmkj5YzQRT+DPGWUNNPMs8JntshwyC/fexQJ2fe8FrnkcZbE"
        "PZ+tNtLMHTro5jF9BAYZczet75hkmllnH3SeT6yzTYZd9jnmRMr/8VQ8FFJECZXUcZ0btJCkg056eEwfgUGe8ZLXjPuZb3SG"
        "eZb4xDpbvrarB2Tf9/r347GTmkMBRZRQRoI6Gty5oXfopJse+hhgiKeMuvdC04zbhFXW2WCbDAf84pi8Tp8357nU6fe9FlNG"
        "hWdCDQ0kSfHI+bCOkOYtE0wxwwJL7LHvbtYD75MccimmjMQDvyu1Vdv1Mb12vw4zwnPGmWTW19Z1kwy7HHDoPPHhckgyxCxr"
        "FP53OdTwP6DzsMY="
    ),
    12: (
        "eNrTOazdZAPEAA5aA0k="
    ),
    13: (
        "eNrbcUO7qeSmdhMAFG8EOA=="
    ),
    14: (
        "eNrz+KvdlAPEABI+BAk="
    ),
    20: (
        "eNq70KvdBAAFwwIL"
    ),
    21: (
        "eNr70afdJNOv3QQAEisDjA=="
    ),
    22: (
        "eNqr4dVpAgAC9QE4"
    ),
    24: (
        "eNrLeavdBAAFUwIH"
    ),
    26: (
        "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"
        "jwOOOeGMK26Icvq/cPB/m1zT9g=="
    ),
    27: (
        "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"
        "/l37gCre0EEf/x893Su3"
    ),
    28: (
        "eNoN1H9EnXscwPHrMblyXclMJrkyR3qSZGYymeSYSSZXkkySzJXWWuu2s27yuJIkmUwmmRyZJFcmR5JkklyZI+ePY44kmcxM"
        "ksl13NcfL+/P9/M98ej8GHsaRlPM8IYkq6SehkFas5xwxjkX9j/1h1EBJcSopqY/DGq1njhNPKKDTndd2kMvQ4wQMc4Uc16T"
        "1BXWWGeLbftdPSTHkfOxfuOCK/IEz8Lo52dhUKglSlRGjCpqqaOeBh7STAttdPgbom4l6mPQnNARHdVJZsxEcyywygab9lu6"
        "yz4HHNplNEuOI+dTvSIY8D+kkF8pGvDMlJpjVJir9A73aHR+oM08Mrdqh3ZpD32MORNNMMciy6zYp3RTiQ5IkyXHV3uiK/IE"
        "zz0TFc89g9bobY3zkCbnZm2hlTbnLu3WfgbMCSKmecsCK+7WdVv3NU2GLDlO+e7uXC+5onAwjIq5wU3KqBgMA6J7NNJMFz30"
        "MuI+0gnmzPP6njVSbNpt6Z4SpcmQ5YQf5AlehNEvlFBGOVXU0UCcFh7zhAGGGXvhfdAJpswzOqtv9C0LJFlmhz0+kSHHGefk"
        "KRgKo+tDYXBDy6ikyrlG72q9PtBmbaWdbnrtiPoZZIxxJplyN62zzPPOOanLrPKBlN2G7rDPJ7LkOOOSoj/DgKhUY1qj94mb"
        "O7WfGeac53lvXtFN3dY9PdBrwz77lA/7bWCUcd6xxDJrpNjkgDRf+Eqe6pe+KzQQ53c6ePIyDIj6SDDmPMW0+TXz5gVN6pKu"
        "sk7KeVO39aPukybDZ47sj/Ubl1xLhEFBwudFi/W63tQyblHNXZrsW7VDH2sv/eZBHWWSGWbtFnSRJZb5YJfSLT6ad3WfNJ85"
        "sSM644Ir/rMLXnkuil55Ni3VW1pNLXdopoVW2ty3a68m9G8mec0ciyyxzBrrbLDFDhmyHPOF71ySp2TE94gYtdRRTwNxmmij"
        "ix7+YIgEk0wzT5I0GY45p/Avv1sUU06MSu7TSDud9DHAKBETTLHIEv+wwRb/ckiOU75yRZ7C0TD6jUqquU0d/wNNk9iq"
    ),
    32: (
        "eNr7MF+7CQAGeQI9"
    ),
    34: (
        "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"
    ),
    37: (
        "eNoV1H9EnH8AwPGczNdMZpIkmUzSZZI5mSSZmUmS5CRprbXW+rZkkiR5JEmSSZKcSWYmmZMkSTKZJMlkknwlMyeTZDIn39f+"
        "eHl/fjyfe56rx6U0hUMpTeHgH9K4QzpZ5JJHAcVEeMRjqok6W6+NtNBOFwHDTDDJDHMsEGeVdbY5JMEFv7n++xzP3J98ip6F"
        "QwQPKaOCp1RRTwsddPPWtb0aMGT8ThdZYYtd9jjgkFMSnJPkmgfN4aCEMip4TCW1NNJMG51000MvQ4wyziTTxJhjnk8s8pk4"
        "y6ywyjpbbLPTHA4d6Qlnxr805Xk4SCWNDLLJJY8CiiihlAoeU0Ud9TTSSjvd9DDAMKNMEeMDi8RZeh4OrekmX9hhlz3r+3rI"
        "kfGx/iTBBZfWrvT67zO3eK+4RRq3W8KhO5pFtnGBFvHA+KGWUUE1tUSpp40Oeuij3/UjOsYk08wS4yOfiLPMKuts8pUd9vju"
        "MwiOOeHU/EyThF6Eg5ukvwiHCLLI5i73yOc+RUQoo4pq19drB13GBL1K0M+gcaDTvGeeOGtssc03jjjhnCtnknqj1TNxqzUc"
        "uq0ZZJFHPgXc54H9iD6kjEfmVVpHPQ000kIr7XTRQx8DDDPi3KiOM8kUM8xaj+kc88YEC3w2jusyq6yZb+gX3dJd9jngu7VD"
        "/UmCcy6t/dY/JI2vNfWl78vtl76zppNJFjncJY9C+8UaoYRSnlJNDVHqaaSZNrroZogRJpj1OTGNs8Qya9bW9Qtf2WWfb9YP"
        "9D8lOOGUHyQ4t/5Hk6S1+V0lvc37pBlkcdc8V/MooIgIJZRSbr9Cn1JpXKO1RI0JGmihzbxbRxhjhlnmWGCZTbbYZs/1B3rI"
        "BdfceuUdJ59CiimhnEc8oYboK/fWRppopp0e+hljnHdMMUOM984t6hLLrLHJHj9I8IsLkq4lSG33zpNGJtnt4VCO5hIhSjMd"
        "1gm6GGSYcSaJscQKG2zzjSNOueTKeYIkqa/dk1ukk0kO5a/9/bWWKA200k4H3fTQxwABw4wx62xMP7HIEivWVnWDXfY55pQE"
        "51xzo8NvaEc4lKn3KKCQYiKUUUUNdURppIV2OumhjwEChhnlHTPMMe8eH/Qzy2ywxS77HNlP6BkXJEn917P9Gw7d1DTukEE2"
        "uRRQSDERSiingipqqHW+ThtoppVOuulhgCFGGGWcSWemNca8McEHVthhn+8cc8oFV1yT0ul/Sg65FHaGQwRFRCg1JyjnCZVU"
        "U0uUFjp4S69rB3WMCWJ8ZIE4y6yzyRZnnDuT8sbfjTTSKSJC+ZtwqFKbtE276KPffFDHmGCKeRZZsbevh5zygwQXXNr7Hxdd"
        "vE0="
    ),
    40: (
        "eNp7MlG7CQAGHwIj"
    ),
    41: (
        "eNrTuajTZHJJp6kGiGcAMQA8sQd0"
    ),
    42: (
        "eNp7c1G3ieWSbpMMEJsAsQ8QpwBxDRAvAOIjQPwCiHku6zYBANkVFVA="
    ),
    44: (
        "eNp7c0CnieGgTpMEEEcAMQA/vQcY"
    ),
    50: (
        "eNrjydVu0gFiAAm+Am0="
    ),
}


def seeds(overlay_id: int) -> list[tuple[int, str]]:
    blob = _BLOBS.get(overlay_id)
    if not blob:
        return []
    raw = zlib.decompress(base64.b64decode(blob))
    out: list[tuple[int, str]] = []
    for (value,) in struct.iter_unpack("<I", raw):
        thumb = bool(value & 0x80000000)
        out.append((value & 0x7FFFFFFF, "thumb" if thumb else "arm"))
    return out
