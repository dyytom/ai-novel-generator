# chapter_maker.py
# 章节保存与章节合并的工具
import os

def save_chapter(content: str, index: int):
    """
    单章内容保存为 md 文件
    """
    os.makedirs('novels', exist_ok=True)
    filename = f'novels/chapter_{index:02d}.md'
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(content)


def merge_chapters(total: int):
    """
    每10章合并为txt，每100章合并为大文件
    """
    os.makedirs('novels', exist_ok=True)
    # 合并每10章
    for group in range(1, (total // 10) + 2):
        start = (group - 1) * 10 + 1
        end = min(group * 10, total)
        chapter_files = [f'novels/chapter_{i:02d}.md' for i in range(start, end + 1) if os.path.exists(f'novels/chapter_{i:02d}.md')]
        if chapter_files:
            with open(f'novels/{group*10}_chapters.txt', 'w', encoding='utf-8') as fout:
                for fname in chapter_files:
                    with open(fname, encoding='utf-8') as fin:
                        fout.write(fin.read() + '\n---\n')
    # 合并100章
    if total >= 100:
        all_files = [f'novels/chapter_{i:02d}.md' for i in range(1, 101) if os.path.exists(f'novels/chapter_{i:02d}.md')]
        with open('novels/100_chapters.txt', 'w', encoding='utf-8') as fout:
            for fname in all_files:
                with open(fname, encoding='utf-8') as fin:
                    fout.write(fin.read() + '\n---\n')
