import os
import random
from generator.model_api import generate_chapter
from generator.chapter_maker import save_chapter, merge_chapters

def get_user_prompts():
    print('—— AI小说自动生成 ——')
    print('请输入2-3个关键词（用空格分隔）：')
    keywords = input().strip()
    print('请选择小说类型（如 现代都市、玄幻修仙、重生逆袭、悬疑推理、穿越等，可留空随机）：')
    novel_type = input().strip() or '随机'
    return keywords, novel_type

def main():
    keywords, novel_type = get_user_prompts()
    num_chapters = random.randint(5, 10)
    print(f'本次将生成 {num_chapters} 章')
    os.makedirs('novels', exist_ok=True)
    chapters = []
    for idx in range(1, num_chapters+1):
        chapter_title = f'第{idx}章'
        prompt = f"关键词：{keywords}，类型：{novel_type}，章节：{chapter_title}"
        content = generate_chapter(prompt, idx)
        save_chapter(content, idx)
        chapters.append(content)
        print(f'已生成：{chapter_title}')
    merge_chapters(num_chapters)
    print(f'所有章节已生成并保存在 novels 文件夹！')

if __name__ == '__main__':
    main()
