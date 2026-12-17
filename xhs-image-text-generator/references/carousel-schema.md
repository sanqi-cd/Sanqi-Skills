# Carousel Data Contract

Use `carousel.json` as the single source of truth for page copy and visual roles:

```json
{
  "topic": "主题",
  "audience": "目标人群",
  "angle": "唯一叙事角度",
  "visual_system": {
    "style": "editorial utility",
    "background": "#F6F4EE",
    "foreground": "#1D2420",
    "accent": "#E5484D"
  },
  "pages": [
    {
      "number": 1,
      "role": "cover",
      "title": "主标题",
      "subtitle": "副标题",
      "bullets": [],
      "visual_note": "可检验的画面说明",
      "source_note": "事实来源或留空"
    }
  ]
}
```

## Constraints

- Include 6-10 pages with consecutive `number` values starting at 1.
- Use `cover` only for page 1. Reserve `cta` or `summary` for the last page. For interior pages use `pain`, `overview`, `step`, `example`, `warning`, `content` or a short Chinese label.
- Keep titles at 28 Chinese characters or fewer, subtitles at 44, and each bullet at 48.
- Use at most six bullets per page and one dominant information goal per page.
- Preserve factual claims in `source_note`; do not invent data, testimonials, or product capabilities.
- Use a nonempty `style` description and six-digit hex colors. Foreground/background contrast must reach 4.5:1. The renderer uses the colors and role. Style and `visual_note` (1–120 characters) guide art direction.
- For intentional line breaks in titles, write `"title": "刚接手项目，\n周会说什么？"`. Check actual wrapping on a narrow screen. Count the newline toward the character limit. Shorten text if a card exceeds the safe area.
- Keep source labels short. Put full citations or long links in the manifest.
