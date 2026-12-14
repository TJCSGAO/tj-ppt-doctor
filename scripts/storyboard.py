"""Before drawing a full deck, check the body-page plan in speaking order.
check([(3, '主图环读', ''), (4, '对照矩阵', '浅底通栏'), (5, '闭环路线', '')])
Use a consistent layout name per reading pattern. Empty footer means no full strip.
"""
def check(body):
    """Validate (slide number, layout family, full-width footer style or '') rows."""
    rows = [(int(n), layout.strip(), (footer or '').strip()) for n, layout, footer in body]
    if not rows:
        raise ValueError('分镜缺少正文页')
    errors = []
    for i, (n, layout, footer) in enumerate(rows):
        if not layout or n < 1 or (i and n <= rows[i-1][0]):
            raise ValueError(f'第 {n} 页缺构图或页序错误')
        if i and layout == rows[i-1][1]:
            errors.append(f'第 {rows[i-1][0]}、{n} 页构图重复')
        if i >= 2 and footer and footer == rows[i-1][2] == rows[i-2][2]:
            errors.append(f'至第 {n} 页同式通栏连续使用超过两页')
        if i >= 7 and len({r[1] for r in rows[i-7:i+1]}) < 5:
            errors.append(f'第 {rows[i-7][0]}–{n} 页的八页正文少于五种构图')
    if errors:
        raise ValueError('\n'.join(errors))
