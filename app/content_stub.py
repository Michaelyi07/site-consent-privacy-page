"""Stub for the content-management integration (interface stub per the order:
/privacy content comes from the CMS page with page_type=privacy; the CMS itself
belongs to another ticket).

Integration point for the CMS ticket: replace load_privacy_page() with a call
to the content-management service and keep the returned dict shape
(page_type, title, body_markdown).
"""
from __future__ import annotations

STUB_PAGE = {
    "page_type": "privacy",
    "title": "隐私政策",
    "body_markdown": (
        "本页内容为示例占位内容（虚构），正式政策文本由内容管理（page_type=privacy）提供。\n\n"
        "一、我们如何收集信息：仅在您主动提交预约参观或入会申请时收集您填写的联系信息，"
        "用于后续沟通安排。\n\n"
        "二、我们如何使用信息：用于联系回访、安排参观、入会评估，不用于其他用途。\n\n"
        "三、信息保存：未转化资料自收集起 12 个月后进行匿名化处理。\n\n"
        "四、您的权利：您可以撤回同意并申请删除相关资料，处理方式见页面授权说明。"
    ),
}


def load_privacy_page() -> dict:
    """CMS stub — returns the privacy page content dict."""
    return dict(STUB_PAGE)
