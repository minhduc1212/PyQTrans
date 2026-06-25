from core import Translator, TranslationMode

t = Translator()
t.load_dictionaries(
    han_viet_path="ChinesePhienAmWords.txt",
    vietphrase_path="VietPhrase.txt",
    names_path="Names.txt",
    luat_nhan_path="LuatNhan.txt",
)

text = """
大奉京兆府，监牢。
许七安幽幽醒来，嗅到了空气中潮湿的腐臭味，令人轻微的不适，胃酸翻涌。
这扑面而来的臭味是怎么回事，家里的二哈又跑床上拉屎来了……根据熏人程度，怕不是在我头顶拉的……
许七安家里养了一条狗，品种哈士奇，俗称二哈
"""
print(t.to_vietphrase_one_meaning(text))
