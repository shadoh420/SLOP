# SLOP

Shadoh's library of programs. Small command-line tools. Each tool is one Python file.

## Requirements

- Python 3.10 or later.
- Pillow, for `frame-diff.py` only.

## Tools

| Tool | Function |
|---|---|
| `frame-diff.py` | Compares two images, or two folders of images. Shows the pixel difference. |
| `presentmon-summary.py` | Shows frame-time data from a PresentMon CSV file. |
| `nunit-failures.py` | Shows the failed tests in an NUnit 3 XML file. |
| `profile-marker-diff.py` | Compares the profiler markers of two captures. |
| `alloc-stack-summary.py` | Shows the methods that allocate the most memory. |
| `q3-bsp-inspect.py` | Shows data from a Quake 3 map (BSP) file. |
| `unity-guid-copy.py` | Copies Unity assets and their dependencies to a different project. |

## Use

To see the options of a tool, do this command:

```
python frame-diff.py --help
```

## Tests

To do the tests, do these commands:

```
python tests/test_small_tools.py
python tests/test_q3_bsp_inspect.py
python tests/test_unity_guid_copy.py
```

## License

MIT. Refer to `LICENSE`.
