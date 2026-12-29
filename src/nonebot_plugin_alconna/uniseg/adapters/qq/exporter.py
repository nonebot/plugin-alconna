from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any
from typing_extensions import override

from nonebot.adapters import Bot, Event
from nonebot.adapters.qq.bot import Bot as QQBot
from nonebot.adapters.qq.event import (
    C2CMessageCreateEvent,
    ChannelEvent,
    DirectMessageCreateEvent,
    ForumEvent,
    FriendRobotEvent,
    GroupMessageCreateEvent,
    GroupRobotEvent,
    GuildEvent,
    GuildMemberEvent,
    GuildMessageEvent,
    InteractionCreateEvent,
    MessageAuditEvent,
    MessageReactionEvent,
)
from nonebot.adapters.qq.event import Event as QQEvent
from nonebot.adapters.qq.message import Message, MessageSegment
from nonebot.adapters.qq.models import PostC2CMessagesReturn, PostGroupMessagesReturn
from nonebot.adapters.qq.models.common import (
    Action,
    InlineKeyboard,
    InlineKeyboardRow,
    MessageArk,
    MessageArkKv,
    MessageArkObj,
    MessageArkObjKv,
    MessageKeyboard,
    Permission,
    RenderData,
)
from nonebot.adapters.qq.models.common import Button as ButtonModel
from nonebot.adapters.qq.models.guild import Message as GuildMessage
from tarina import LRU, lang

from nonebot_plugin_alconna.uniseg.constraint import SupportScope
from nonebot_plugin_alconna.uniseg.exporter import MessageExporter, SerializeFailed, SupportAdapter, Target, export
from nonebot_plugin_alconna.uniseg.segment import (
    At,
    AtAll,
    Audio,
    Button,
    Emoji,
    File,
    Hyper,
    Image,
    Keyboard,
    Reply,
    Text,
    Video,
    Voice,
)

style_dict = {
    "grey": 0,
    "secondary": 0,
    "blue": 1,
    "primary": 1,
    "success": 1,
    "info": 2,
    "warning": 3,
    "danger": 3,
    "link": 4,
}


@dataclass
class ButtonSegment(MessageSegment):
    @override
    def __str__(self) -> str:
        return "<$qq.button>"


@dataclass
class ButtonRowSegment(MessageSegment):
    @override
    def __str__(self) -> str:
        return "<$qq.button_row>"


def _get_msg_idx(event: C2CMessageCreateEvent | GroupMessageCreateEvent) -> str | None:
    if event.message_scene:
        for ext in event.message_scene.ext:
            if ext.startswith("msg_idx="):
                return ext.removeprefix("msg_idx=") or event.msg_idx
    return event.msg_idx


class QQMessageExporter(MessageExporter[Message]):
    def __init__(self):
        super().__init__()
        self.id_ref_cache = LRU(16)

    @classmethod
    def get_adapter(cls) -> SupportAdapter:
        return SupportAdapter.qq

    def get_message_type(self):
        return Message

    def get_target(self, event: Event, bot: Bot | None = None) -> Target:
        if isinstance(event, GuildMessageEvent):
            if event.__type__.value.startswith("DIRECT"):
                return Target(
                    str(event.author.id),
                    str(event.guild_id),
                    channel=True,
                    private=True,
                    source=str(event.id),
                    adapter=self.get_adapter(),
                    self_id=bot.self_id if bot else None,
                    scope=SupportScope.qq_api,
                )  # noqa: E501
            return Target(
                str(event.channel_id),
                str(event.guild_id),
                channel=True,
                source=str(event.id),
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, GuildEvent):
            return Target(
                str(event.id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, GuildMemberEvent):
            return Target(
                str(event.user.id),  # type: ignore
                str(event.guild_id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, ChannelEvent):
            return Target(
                str(event.id),
                str(event.guild_id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, MessageAuditEvent):
            return Target(
                str(event.channel_id),
                str(event.guild_id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, MessageReactionEvent):
            return Target(
                str(event.channel_id),
                str(event.guild_id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, ForumEvent):
            return Target(
                str(event.channel_id),
                str(event.guild_id),
                channel=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, C2CMessageCreateEvent):
            return Target(
                str(event.author.id),
                private=True,
                source=str(event.id),
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                extra={"qq.reply_seq": event._reply_seq},
                scope=SupportScope.qq_api,
            )
        if isinstance(event, GroupMessageCreateEvent):
            return Target(
                event.group_openid,
                source=str(event.id),
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                extra={"qq.reply_seq": event._reply_seq},
                scope=SupportScope.qq_api,
            )
        if isinstance(event, InteractionCreateEvent):
            if event.group_openid:
                return Target(
                    event.group_openid,
                    source=event.event_id or "",
                    adapter=self.get_adapter(),
                    self_id=bot.self_id if bot else None,
                    scope=SupportScope.qq_api,
                    extra={"qq.interaction": True},
                )
            if event.channel_id:
                return Target(
                    event.channel_id,
                    event.guild_id or "",
                    channel=True,
                    source=event.event_id or "",
                    adapter=self.get_adapter(),
                    self_id=bot.self_id if bot else None,
                    scope=SupportScope.qq_api,
                    extra={"qq.interaction": True},
                )
            if event.user_openid:
                return Target(
                    event.user_openid,
                    private=True,
                    source=event.event_id or "",
                    adapter=self.get_adapter(),
                    self_id=bot.self_id if bot else None,
                    scope=SupportScope.qq_api,
                    extra={"qq.interaction": True},
                )
            if event.guild_id:
                return Target(
                    event.guild_id,
                    channel=True,
                    private=True,
                    source=event.event_id or "",
                    adapter=self.get_adapter(),
                    self_id=bot.self_id if bot else None,
                    scope=SupportScope.qq_api,
                    extra={"qq.interaction": True},
                )
            raise NotImplementedError("QQ interaction has no reply destination")
        if isinstance(event, FriendRobotEvent):
            return Target(
                event.openid,
                private=True,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        if isinstance(event, GroupRobotEvent):
            return Target(
                event.group_openid,
                adapter=self.get_adapter(),
                self_id=bot.self_id if bot else None,
                scope=SupportScope.qq_api,
            )
        raise NotImplementedError

    def get_message_id(self, event: Event) -> str:
        if isinstance(event, InteractionCreateEvent):
            if event.data.resolved.message_id is None:
                raise NotImplementedError("QQ interaction has no source message ID")
            return event.data.resolved.message_id
        if isinstance(event, (C2CMessageCreateEvent, GroupMessageCreateEvent)):
            # QQ references use msg_idx, while Target.source must keep the API's msg_id.
            return _get_msg_idx(event) or event.id
        assert isinstance(event, GuildMessageEvent)
        return str(event.id)

    @export
    async def text(self, seg: Text, bot: Bot | None) -> "MessageSegment":
        if seg.extract_most_style() == "markdown":
            return MessageSegment.markdown(seg.text)
        if seg.styles:
            return MessageSegment.markdown(str(seg))
        return MessageSegment.text(seg.text)

    @export
    async def at(self, seg: At, bot: Bot | None) -> "MessageSegment":
        if seg.flag == "channel":
            return MessageSegment.mention_channel(seg.target)
        if seg.flag == "user":
            return MessageSegment.mention_user(seg.target)
        raise SerializeFailed(
            lang.require("nbp-uniseg", "failed_segment").format(adapter="qq", seg=seg, target="mention")
        )

    @export
    async def at_all(self, seg: AtAll, bot: Bot | None) -> "MessageSegment":
        return MessageSegment.mention_everyone()

    @export
    async def emoji(self, seg: Emoji, bot: Bot | None) -> "MessageSegment":
        return MessageSegment.emoji(seg.id)

    @export
    async def media(self, seg: Image | Voice | Video | Audio | File, bot: Bot | None) -> "MessageSegment":
        name = seg.__class__.__name__.lower()
        method = {
            "image": MessageSegment.image,
            "voice": MessageSegment.audio,
            "video": MessageSegment.video,
            "audio": MessageSegment.audio,
            "file": MessageSegment.file,
        }[name]

        if seg.url:
            return method(seg.url)
        if seg.__class__.to_url and seg.raw:
            return method(
                await seg.__class__.to_url(seg.raw, bot, None if seg.name == seg.__default_name__ else seg.name)
            )
        if seg.__class__.to_url and seg.path:
            return method(
                await seg.__class__.to_url(seg.path, bot, None if seg.name == seg.__default_name__ else seg.name)
            )

        file_method = {
            "image": MessageSegment.file_image,
            "voice": MessageSegment.file_audio,
            "video": MessageSegment.file_video,
            "audio": MessageSegment.file_audio,
            "file": MessageSegment.file_file,
        }[name]
        if seg.raw:
            return file_method(seg.raw_bytes)
        if seg.path:
            return file_method(Path(seg.path))
        raise SerializeFailed(lang.require("nbp-uniseg", "invalid_segment").format(type="image", seg=seg))

    @export
    async def reply(self, seg: Reply, bot: Bot | None) -> "MessageSegment":
        return MessageSegment.reference(seg.id)

    def _button(self, seg: Button, bot: Bot | None):
        if seg.permission == "all":
            perm = Permission(type=2)
        elif seg.permission == "admin":
            perm = Permission(type=1)
        elif seg.permission[0].flag == "role":
            perm = Permission(type=3, specify_role_ids=[i.target for i in seg.permission])
        else:
            perm = Permission(type=0, specify_user_ids=[i.target for i in seg.permission])
        label = str(seg.label)

        return ButtonModel(
            id=seg.id or (label if seg.flag == "action" else None),
            render_data=RenderData(
                label=label,
                visited_label=seg.clicked_label or label,
                style=style_dict[seg.style] if seg.style else 0,
            ),
            action=Action(
                type=0 if seg.flag == "link" else 1 if seg.flag == "action" else 2,
                data=seg.text or seg.url or (label if seg.flag != "action" else None),
                enter=True if seg.flag == "enter" else False if seg.flag == "input" else None,
                unsupport_tips="该版本暂不支持查看此消息，请升级至最新版本。",
                permission=perm,
            ),
        )

    @export
    async def button(self, seg: Button, bot: Bot | None):
        return ButtonSegment("$qq:button", {"button": self._button(seg, bot)})

    @export
    async def keyboard(self, seg: Keyboard, bot: Bot | None):
        if not seg.children:
            if not seg.id:
                raise SerializeFailed(lang.require("nbp-uniseg", "invalid_segment").format(type="keyboard", seg=seg))
            return MessageSegment.keyboard(MessageKeyboard(id=seg.id))
        if len(seg.children) > 25:
            raise SerializeFailed(lang.require("nbp-uniseg", "invalid_segment").format(type="keyboard", seg=seg))
        buttons = [self._button(child, bot) for child in seg.children]
        if len(buttons) < 6 and not seg.row:
            return ButtonRowSegment("$qq:button_row", {"buttons": buttons})
        rows = [
            InlineKeyboardRow(buttons=buttons[i : i + (seg.row or 5)]) for i in range(0, len(buttons), seg.row or 5)
        ]
        return MessageSegment.keyboard(MessageKeyboard(content=InlineKeyboard(rows=rows)))

    @export
    async def hyper(self, seg: Hyper, bot: Bot | None):
        if seg.format == "xml":
            raise SerializeFailed(lang.require("nbp-uniseg", "invalid_segment").format(type="hyper", seg=seg))
        data = seg.content
        if not isinstance(data, dict):
            raise SerializeFailed(lang.require("nbp-uniseg", "invalid_segment").format(type="hyper", seg=seg))
        return MessageSegment.ark(
            MessageArk(
                template_id=data["template_id"],
                kv=[
                    (
                        MessageArkKv(key=key, value=value)
                        if isinstance(value, str)
                        else MessageArkKv(
                            key=key,
                            obj=[MessageArkObj(obj_kv=[MessageArkObjKv(key=k, value=v) for k, v in value.items()])],
                        )
                    )
                    for key, value in data["kv"].items()
                ],
            )
        )

    async def send_to(self, target: Target | Event, bot: Bot, message: Message, **kwargs):
        assert isinstance(bot, QQBot)
        if TYPE_CHECKING:
            assert isinstance(message, self.get_message_type())

        kb = None
        if message.has("$qq:button"):
            buttons = [seg.data["button"] for seg in message.get("$qq:button")]
            message = message.exclude("$qq:button")
            rows = [InlineKeyboardRow(buttons=buttons[i : i + 5]) for i in range(0, len(buttons), 5)]
            kb = MessageKeyboard(content=InlineKeyboard(rows=rows))

        if message.has("$qq:button_row"):
            rows = [InlineKeyboardRow(buttons=seg.data["buttons"]) for seg in message.get("$qq:button_row")]
            message = message.exclude("$qq:button_row")
            if not kb:
                kb = MessageKeyboard(content=InlineKeyboard(rows=rows))
            else:
                assert kb.content
                assert kb.content.rows
                kb.content.rows += rows
        if kb:
            message.append(MessageSegment.keyboard(kb))

        if isinstance(target, Event):
            assert isinstance(target, QQEvent)
            if isinstance(target, (C2CMessageCreateEvent, GroupMessageCreateEvent)):
                if ref_idx := _get_msg_idx(target):
                    self.id_ref_cache[target.id] = ref_idx
                message = message.exclude("mention_channel")
            return await bot.send(event=target, message=message, **kwargs)

        if target.extra.get("qq.interaction", False):
            if target.channel:
                if target.private:
                    return await bot.send_to_dms(
                        guild_id=target.id, message=message, event_id=target.source or None, **kwargs
                    )
                return await bot.send_to_channel(
                    channel_id=target.id, message=message, event_id=target.source or None, **kwargs
                )
            message = message.exclude("mention_channel")
            if target.private:
                return await bot.send_to_c2c(
                    openid=target.id, message=message, event_id=target.source or None, **kwargs
                )
            return await bot.send_to_group(
                group_openid=target.id, message=message, event_id=target.source or None, **kwargs
            )

        if target.extra.get("qq.reply_seq") is not None:
            target.extra["qq.reply_seq"] += 1

        if target.channel:
            if target.private:
                if not target.parent_id:
                    raise NotImplementedError
                dms = await bot.post_dms(recipient_id=target.id, source_guild_id=target.parent_id)
                # 私信需要使用 post_dms_messages
                # https://bot.q.qq.com/wiki/develop/api/openapi/dms/post_dms_messages.html#%E5%8F%91%E9%80%81%E7%A7%81%E4%BF%A1
                return await bot.send_to_dms(
                    guild_id=dms.guild_id,  # type: ignore
                    message=message,
                    msg_id=target.source,
                    **kwargs,  # type: ignore
                )
            return await bot.send_to_channel(channel_id=target.id, message=message, msg_id=target.source, **kwargs)
        message = message.exclude("mention_channel")
        if target.private:
            res = await bot.send_to_c2c(
                openid=target.id,
                message=message,
                msg_id=target.source,
                msg_seq=target.extra.get("qq.reply_seq"),
                msg_ref_id=self.id_ref_cache.get(target.source),
                **kwargs,
            )
        else:
            res = await bot.send_to_group(
                group_openid=target.id,
                message=message,
                msg_id=target.source,
                msg_seq=target.extra.get("qq.reply_seq"),
                msg_ref_id=self.id_ref_cache.get(target.source),
                **kwargs,
            )
        return res

    async def recall(self, mid: Any, bot: Bot, context: Target | Event):
        assert isinstance(bot, QQBot)
        if isinstance(mid, GuildMessage):
            if isinstance(context, Target):
                if context.private:
                    await bot.delete_dms_message(
                        guild_id=mid.guild_id,
                        message_id=mid.id,
                    )
                else:
                    await bot.delete_message(
                        channel_id=mid.channel_id,
                        message_id=mid.id,
                    )
            elif isinstance(context, DirectMessageCreateEvent):
                await bot.delete_dms_message(
                    guild_id=mid.guild_id,
                    message_id=mid.id,
                )
            else:
                await bot.delete_message(
                    channel_id=mid.channel_id,
                    message_id=mid.id,
                )
        elif isinstance(mid, PostGroupMessagesReturn):
            if isinstance(context, Target):
                if not context.private:
                    await bot.delete_group_message(
                        group_openid=context.id,
                        message_id=mid.id,  # type: ignore
                    )
            elif isinstance(context, GroupMessageCreateEvent):
                await bot.delete_group_message(
                    group_openid=context.group_openid,
                    message_id=mid.id,  # type: ignore
                )
        elif isinstance(mid, PostC2CMessagesReturn):
            if isinstance(context, Target):
                if context.private:
                    await bot.delete_c2c_message(
                        openid=context.id,
                        message_id=mid.id,  # type: ignore
                    )
            elif isinstance(context, C2CMessageCreateEvent):
                await bot.delete_c2c_message(
                    openid=context.author.id,
                    message_id=mid.id,  # type: ignore
                )
        elif isinstance(mid, str):
            if isinstance(context, GuildMessageEvent):
                await bot.delete_message(
                    channel_id=context.channel_id,
                    message_id=mid,
                )
            elif isinstance(context, C2CMessageCreateEvent):
                await bot.delete_c2c_message(
                    openid=context.author.id,
                    message_id=mid,
                )
            elif isinstance(context, GroupMessageCreateEvent):
                await bot.delete_group_message(
                    group_openid=context.group_openid,
                    message_id=mid,
                )

    async def reaction(self, emoji: Emoji, mid: Any, bot: Bot, context: Target | Event, delete: bool = False):
        assert isinstance(bot, QQBot)
        assert emoji.id.isdigit()
        # https://bot.q.qq.com/wiki/develop/api-v2/openapi/emoji/model.html#EmojiType
        emj_type = 1 if int(emoji.id) < 5000 else 2
        if isinstance(mid, GuildMessage):
            if delete:
                await bot.delete_own_message_reaction(
                    channel_id=mid.channel_id,
                    message_id=mid.id,
                    type=emj_type,
                    id=emoji.id,
                )
            else:
                await bot.put_message_reaction(
                    channel_id=mid.channel_id,
                    message_id=mid.id,
                    type=emj_type,
                    id=emoji.id,
                )
        elif isinstance(mid, str) and isinstance(context, GuildMessageEvent):
            if delete:
                await bot.delete_own_message_reaction(
                    channel_id=context.channel_id,
                    message_id=mid,
                    type=emj_type,
                    id=emoji.id,
                )
            else:
                await bot.put_message_reaction(
                    channel_id=context.channel_id,
                    message_id=mid,
                    type=emj_type,
                    id=emoji.id,
                )

    def get_reply(self, mid: Any):
        if isinstance(mid, GuildMessage):
            return Reply(mid.id)
        if isinstance(mid, (PostGroupMessagesReturn, PostC2CMessagesReturn)):
            # nonebot-adapter-qq 1.7.4 added ext_info to send receipts.
            ext_info = getattr(mid, "ext_info", None)
            if ext_info and ext_info.ref_idx:
                return Reply(ext_info.ref_idx)
            ref_idx = self.id_ref_cache.get(mid.id) if mid.id else None
            if ref_idx:
                return Reply(ref_idx)
        if isinstance(mid, str):
            return Reply(self.id_ref_cache.get(mid, mid))
        raise NotImplementedError
