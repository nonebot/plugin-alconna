import pytest
from arclet.alconna import Alconna, Args
from nonebot import get_adapter, on_message
from nonebot.adapters.qq import Adapter, Bot, Message, MessageSegment
from nonebot.adapters.qq.config import BotInfo
from nonebot.adapters.qq.event import C2CMessageCreateEvent, GroupMessageCreateEvent
from nonebot.adapters.qq.models import (
    Action,
    InlineKeyboard,
    InlineKeyboardRow,
    MessageKeyboard,
    MessageMarkdown,
    MessageMarkdownParams,
    Permission,
    PostC2CMessagesReturn,
    PostGroupMessagesReturn,
    RenderData,
)
from nonebot.adapters.qq.models import Button as QQButton
from nonebot.compat import type_validate_python
from nonebug import App

from tests.fake import fake_message_event_guild


@pytest.mark.parametrize("model", [PostC2CMessagesReturn, PostGroupMessagesReturn])
def test_qq_sent_reply_id(model):
    from nonebot_plugin_alconna.uniseg.adapters.qq.exporter import QQMessageExporter

    exporter = QQMessageExporter()
    result = type_validate_python(model, {"id": "ROBOT1.0_SENT", "ext_info": {"ref_idx": "REFIDX_SENT=="}})
    assert exporter.get_reply(result).id == "REFIDX_SENT=="
    with pytest.raises(NotImplementedError):
        exporter.get_reply(type_validate_python(model, {"id": "ROBOT1.0_SENT"}))


@pytest.mark.asyncio()
@pytest.mark.parametrize("model", [C2CMessageCreateEvent, GroupMessageCreateEvent])
async def test_qq_target_reply_preserves_message_id(model, monkeypatch):
    from nonebot_plugin_alconna.uniseg.adapters.qq.exporter import QQMessageExporter

    exporter = QQMessageExporter()
    data = {
        "id": "ROBOT1.0_RECEIVED",
        "content": "hello",
        "timestamp": "2026-11-03T12:43:27+08:00",
        "author": {"id": "42", "user_openid": "42"},
    }
    if model is GroupMessageCreateEvent:
        data.update(
            group_id="100",
            group_openid="100",
            author={"id": "42", "member_openid": "42", "bot": False, "member_role": "member"},
        )
    assert exporter.get_message_id(type_validate_python(model, data)) == "ROBOT1.0_RECEIVED"
    data["message_scene"] = {"source": "chat", "ext": ["ref_msg_idx=REFIDX_OTHER", "msg_idx=REFIDX_RECEIVED=="]}
    event = type_validate_python(model, data)
    message_id = exporter.get_message_id(event)
    assert message_id == "ROBOT1.0_RECEIVED"

    async def request(self, req):
        assert req.json["msg_id"] == "ROBOT1.0_RECEIVED"
        assert req.json["message_reference"]["message_id"] == "REFIDX_RECEIVED=="
        return {"id": "ROBOT1.0_SENT"}

    monkeypatch.setattr(Bot, "_request", request)
    bot = Bot(get_adapter(Adapter), "1001", BotInfo(id="1001", secret="test"))
    target = exporter.get_target(event, bot)
    message = Message(MessageSegment.reference(message_id)) + "reply"
    result = await exporter.send_to(target, bot, message)
    assert result.id == "ROBOT1.0_SENT"


@pytest.mark.asyncio()
async def test_send(app: App):
    from nonebot_plugin_alconna import At, on_alconna

    def check(name: str):
        if isinstance(name, str):
            return name
        return None

    cmd = on_alconna(Alconna([At], "test", Args["name", check]))

    @cmd.handle()
    async def _():
        await cmd.finish("test!")

    async with app.test_matcher(cmd) as ctx:
        adapter = get_adapter(Adapter)
        bot = ctx.create_bot(base=Bot, adapter=adapter, bot_info=None)
        event = fake_message_event_guild(message=Message("<@5678> test aaaa"))
        ctx.receive_event(bot, event)
        ctx.should_call_send(event, "test!")
        ctx.should_finished()

    from nonebot_plugin_alconna import Button
    from nonebot_plugin_alconna.builtins.uniseg.markdown import Markdown

    matcher = on_message()

    @matcher.handle()
    async def _():
        await (
            Markdown(
                template_id="102060544_1720161790",
                params={
                    "text": ["a"],
                    "image_spec": ["#1024px #648px"],
                    "image": ["http://res.dunnoaskrf.top/gacha_sim_910f39dca8bb930cc35175f23289dd65.png"],
                },
            )
            + Button("enter", "再来一发", text="/十连")
        ).send()

    async with app.test_matcher(matcher) as ctx:
        adapter = get_adapter(Adapter)
        bot = ctx.create_bot(base=Bot, adapter=adapter, bot_info=None)
        event = fake_message_event_guild(message=Message("<@5678> test aaaa"))
        ctx.receive_event(bot, event)
        ctx.should_call_send(
            event,
            MessageSegment.markdown(
                MessageMarkdown(
                    custom_template_id="102060544_1720161790",
                    params=[
                        MessageMarkdownParams(key="text", values=["a"]),
                        MessageMarkdownParams(key="image_spec", values=["#1024px #648px"]),
                        MessageMarkdownParams(
                            key="image",
                            values=["http://res.dunnoaskrf.top/gacha_sim_910f39dca8bb930cc35175f23289dd65.png"],
                        ),
                    ],
                )
            )
            + MessageSegment.keyboard(
                MessageKeyboard(
                    content=InlineKeyboard(
                        rows=[
                            InlineKeyboardRow(
                                buttons=[
                                    QQButton(
                                        render_data=RenderData(label="再来一发", visited_label="再来一发", style=0),
                                        action=Action(
                                            type=2,
                                            data="/十连",
                                            permission=Permission(type=2),
                                            enter=True,
                                            unsupport_tips="该版本暂不支持查看此消息，请升级至最新版本。",
                                        ),
                                    ),
                                ]
                            )
                        ]
                    )
                )
            ),
        )
        ctx.should_finished()
