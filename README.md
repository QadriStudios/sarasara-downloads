# Sarasara downloads

Files that the Sarasara iPhone keyboard downloads, and only when someone asks for them in its settings. There is no app code here. Each file is an asset of a [release](../../releases).

## Japanese dictionary

`japanese-7ed1c6b3.tar.xz` turns kana into kanji, on the phone.

| | |
|---|---|
| Made by | Miwa / ensan, for [azooKey](https://github.com/azooKey/azooKey) |
| Source | [azooKey_dictionary_storage](https://github.com/azooKey/azooKey_dictionary_storage), commit `7ed1c6b3e361e9f453d23beefa344422f4027eb1` |
| Licence | Apache-2.0, in [LICENSE](LICENSE) and inside the file |
| Changes | None to the data. The files are repacked into one, without four empty placeholder files |
| SHA-256 | `3d4369aaa5b05e3efcd23113a59544b757ed034d787d175c72bfb206466e44ee` |

To check a download:

```sh
echo "3d4369aaa5b05e3efcd23113a59544b757ed034d787d175c72bfb206466e44ee  japanese-7ed1c6b3.tar.xz" | shasum -a 256 -c
```

Sarasara isn't affiliated with azooKey.
