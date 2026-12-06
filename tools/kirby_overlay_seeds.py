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
        "/6z5lDHG/wNGVBPc"
    ),
    1: (
        "eNp7oKTR1OKm0dQBwuqaTXuA+A4QM2hoNkUA8Qwg3gHEACuyDiM="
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
        "eNoV1HFEnWscwPG8cs1cmckkyZXJdd7tSuaYmSTXJJOZzJErrZ21dnbWJteRJHklmSSTJHNMMjPJlTnSzUwmV5JkZpJck7mO"
        "mRyZTI772R8f39/zvM973nodp6QzDEo6w+gUZZylkhpqiVFPnGvcIOGedu0gSYrHRIwyyRSzzLHAEiu8YYNd8hT4RvHH8297"
        "Nr9SdzsMiK7QQBMttNJOkjR9/Olsv0aMmJ/qIuts8YFdDshzSJFLXWF0mQaauMZ12uigi14yjPCECaaYIcs8r1gkxxvW2WCz"
        "Kwz29BNfzF+15E4YlVLGOaqooZYYdVymiVbauEU7HSRJ0UeGIUZ5wjRZXrDIEq/vhMGqrrHJtvWO7rJn3tf/KHBkfazFH39j"
        "0neCM8kwOKuVVJljWscl8xVtoIk2EvSQJsMAg86N6ThTzJDlJUvkeMMam2zz0T37+okD8xc9IbgbRqcpvxsGRJX8RpwGWrnh"
        "WrumeWwm6leiQYbNkT5niXU2eM8enzjk2LkT/ak7jH7uDoMzeo5Kaolxyf7vtJszDDHKmL0pfaZzOq8L+pfmdIVV8zs+krc+"
        "0m/6nRNzUUvvef/3PFsrqaaWC/bqNc5VWrhBgg566GOSZ85mdYkcq9bv9B+22OG9vQ/6rxJ9Js+h9Xct6/G7QHlPGFTqLxrT"
        "OuI0WjdpC9fNNzWhPfSZxxhnljkWyLHGOhtsO/tBdylQpOq+3wIuUM9lGmnmJon7YUDUQRcpMgwywVOmmSXLc+cXNccqa2zz"
        "mTxfKXDiHFFpyveNMiqoSoVBtcZJ0EXaHtFjhhllgimyvOYtG7xnjwOOOHbviZY+8BzKqaCaxgfeoyb4g25S9DHAEBGjPHM2"
        "q69Y5DXL9lb0LVvssM8BeQ4pciodBhXpMDpPjHoaaOUmt+ggSYpeMgwwRMQoT5lljnmf+UJzvGWdLXbYcy2vBUofev7DMDit"
        "ZVQRo544jbTS5swt7aaXPjIMMcIYE0w5N6NZ5s1Em+zwkX0OKHBMkYpe75saLvSGAVEdca5aEzXTRpI0/fbHdZIsL1lgiRxr"
        "rPOFQ2dLHvk/KaOcOuI0PgqD69qpPTrAoHlYx5lkmnkWWXZtR3c5IE+BI/uNKxejJGMss835vy9GzfwPEUL71A=="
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
