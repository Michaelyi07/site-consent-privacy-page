"""Consent notice copy next to the form checkbox — 2 sets for the client's
legal review (deliverable). The rendered set is chosen via env
CONSENT_NOTICE_SET=A|B. Every set lists, item by item: collection purposes
(联系回访、安排参观、入会评估 — verbatim per the order), processed fields,
retention (未转化资料 12 个月后匿名化), withdrawal & deletion.

Full Markdown texts live in docs/consent_notice_A.md and docs/consent_notice_B.md.
"""

SET_A = [
    "收集目的：联系回访、安排参观、入会评估。",
    "处理字段：您在表单中填写的姓名、联系电话与意向说明。",
    "保存期限：未转化资料自收集起 12 个月后匿名化处理。",
    "撤回与删除方式：您可随时通过客服渠道撤回同意并申请删除相关资料。",
]

SET_B = [
    "收集目的：为响应您的预约参观或入会申请，我们将联系您进行回访沟通、安排参观行程并开展入会评估。",
    "处理字段：仅限您主动填写的联系信息（如称呼、联系方式）与需求描述。",
    "保存期限：未转化为会员的资料，自收集之日起保存 12 个月，到期即行匿名化。",
    "撤回与删除方式：您可随时联系客服或通过会员中心撤回授权，并要求删除您的资料；已撤回的授权不影响撤回前基于同意进行的处理。",
]

NOTICE_SETS = {"A": SET_A, "B": SET_B}


from . import config


def notice_items() -> list[str]:
    return list(NOTICE_SETS[config.notice_set()])
