import pytest


@pytest.mark.asyncio
async def test_raw_file_keeps_an_explicitly_named_default():
    """`file.bin` 是 File 的默认名, 但显式给出时它就是文件名, 不能被当成"没给名字". (#157)"""
    from nonebot_plugin_alconna.uniseg import File
    from nonebot_plugin_alconna.uniseg.adapters.milky.exporter import MilkyMessageExporter

    segment = await MilkyMessageExporter().file(File(raw=b"hello", name="file.bin"), None)

    assert segment.data["name"] == "file.bin"
    assert segment.data["uri"] == "base64://aGVsbG8="


@pytest.mark.asyncio
async def test_raw_file_keeps_a_custom_name():
    from nonebot_plugin_alconna.uniseg import File
    from nonebot_plugin_alconna.uniseg.adapters.milky.exporter import MilkyMessageExporter

    segment = await MilkyMessageExporter().file(File(raw=b"hello", name="report.bin"), None)

    assert segment.data["name"] == "report.bin"


@pytest.mark.asyncio
async def test_unnamed_raw_file_still_gets_the_default_name():
    from nonebot_plugin_alconna.uniseg import File
    from nonebot_plugin_alconna.uniseg.adapters.milky.exporter import MilkyMessageExporter

    segment = await MilkyMessageExporter().file(File(raw=b"hello"), None)

    assert segment.data["name"] == "file.bin"


@pytest.mark.asyncio
async def test_url_file_still_requires_a_name():
    """url 没有可推断的文件名, 保持"必须显式给名字"的原有约束."""
    from nonebot_plugin_alconna.uniseg import File
    from nonebot_plugin_alconna.uniseg.adapters.milky.exporter import MilkyMessageExporter
    from nonebot_plugin_alconna.uniseg.exporter import SerializeFailed

    with pytest.raises(SerializeFailed):
        await MilkyMessageExporter().file(File(url="https://example.com/report.pdf"), None)
