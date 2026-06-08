"""
技能加载器（Skills Loader）

在Agent中，"技能"是教Agent如何使用工具的指示。

概念解释：
---------
1. 技能文件：Markdown文件（SKILL.md），包含：
   - YAML元数据（前置内容）
   - 自然语言指导

2. 技能的作用：
   - 告诉Agent某个工具如何使用
   - 提供最佳实践和示例
   - 指导Agent做复杂任务
    
3. 技能的来源：
   - 内置技能：resume_agent/skills/ 文件夹
   - 工作区技能：workspace/skills/ 文件夹（用户自定义）
"""

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

import yaml

# 默认内置技能目录（相对于项目根目录）
BUILTIN_SKILLS_DIR = Path(__file__).parent.parent.parent / "skills"

# 正则表达式：提取Markdown前置内容（frontmatter）
_STRIP_SKILL_FRONTMATTER = re.compile(
    r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?",
    re.DOTALL,
)


class SkillsLoader:
    """
    技能加载器。
    
    负责：
    1. 扫描技能文件
    2. 加载和解析技能
    3. 检查技能的前置条件（requirements）
    4. 管理内置技能和自定义技能
    
    技能目录结构：
    ----------------
    skills/
    ├── web_search/
    │   ├── SKILL.md          # 技能文件
    │   └── requirements.txt  # 依赖文件（可选）
    ├── file_edit/
    │   └── SKILL.md
    └── ...
    """

    def __init__(
        self, 
        workspace: Path | None = None, 
        builtin_skills_dir: Path | None = None, 
        disabled_skills: set[str] | None = None
    ):
        """
        初始化技能加载器。
        
        Args:
            workspace: 工作目录路径，None表示不加载工作区技能
            builtin_skills_dir: 内置技能目录（如不指定则使用默认）
            disabled_skills: 禁用的技能名称集合（不会加载这些技能）
        """
        self.workspace = workspace
        self.workspace_skills = workspace / "skills" if workspace else None
        self.builtin_skills = builtin_skills_dir or BUILTIN_SKILLS_DIR
        self.disabled_skills = disabled_skills or set()

    def _skill_entries_from_dir(
        self, 
        base: Path, 
        source: str, 
        *, 
        skip_names: set[str] | None = None
    ) -> list[dict[str, str]]:
        """
        扫描目录，找出所有技能。
        
        Args:
            base: 要扫描的基础目录
            source: 技能源标记（"workspace"或"builtin"）
            skip_names: 要跳过的技能名称集合
            
        Returns:
            技能信息列表
        """
        if not base.exists():
            return []
        
        entries: list[dict[str, str]] = []
        for skill_dir in base.iterdir():
            if not skill_dir.is_dir():
                continue
            
            skill_file = skill_dir / "SKILL.md"
            if not skill_file.exists():
                continue
            
            name = skill_dir.name
            if skip_names is not None and name in skip_names:
                continue
            
            entries.append({
                "name": name,
                "path": str(skill_file),
                "source": source
            })
        
        return entries

    def list_skills(self, filter_unavailable: bool = True) -> list[dict[str, str]]:
        """
        列出所有可用的技能。
        
        Args:
            filter_unavailable: 是否过滤掉不满足条件的技能

        Returns:
            技能信息列表
        """
        # 第1步：加载工作区技能
        skills: list[dict[str, str]] = []
        if self.workspace_skills:
            skills = self._skill_entries_from_dir(self.workspace_skills, "workspace")
        workspace_names = {entry["name"] for entry in skills}
        
        # 第2步：加载内置技能（跳过已有的工作区技能，避免重复）
        if self.builtin_skills and self.builtin_skills.exists():
            skills.extend(
                self._skill_entries_from_dir(
                    self.builtin_skills, 
                    "builtin", 
                    skip_names=workspace_names
                )
            )

        # 第3步：过滤禁用的技能
        if self.disabled_skills:
            skills = [s for s in skills if s["name"] not in self.disabled_skills]

        # 第4步：可选地过滤不可用的技能（依赖检查）
        if filter_unavailable:
            return [
                skill for skill in skills 
                if self._check_requirements(self._get_skill_meta(skill["name"]))
            ]
        
        return skills

    def load_skill(self, name: str) -> str | None:
        """
        加载指定名称的技能。
        
        Args:
            name: 技能名称（目录名）

        Returns:
            技能文件内容，或None如果找不到该技能
        """
        roots: list[Path] = []
        if self.workspace_skills:
            roots.append(self.workspace_skills)
        if self.builtin_skills:
            roots.append(self.builtin_skills)
        
        for root in roots:
            path = root / name / "SKILL.md"
            if path.exists():
                return path.read_text(encoding="utf-8")
        
        return None

    def load_skills_for_context(self, skill_names: list[str]) -> str:
        """
        加载多个技能的内容，用于Agent的上下文。
        
        Args:
            skill_names: 要加载的技能名称列表

        Returns:
            Formatted skills content.
        """
        parts = [
            f"### Skill: {name}\n\n{self._strip_frontmatter(markdown)}"
            for name in skill_names
            if (markdown := self.load_skill(name))
        ]
        return "\n\n---\n\n".join(parts)

    def build_skills_summary(self, exclude: set[str] | None = None) -> str:
        """
        Build a summary of all skills (name, description, path, availability).

        Args:
            exclude: Set of skill names to omit from the summary.

        Returns:
            Markdown-formatted skills summary.
        """
        all_skills = self.list_skills(filter_unavailable=False)
        if not all_skills:
            return ""

        lines: list[str] = []
        for entry in all_skills:
            skill_name = entry["name"]
            if exclude and skill_name in exclude:
                continue
            meta = self._get_skill_meta(skill_name)
            available = self._check_requirements(meta)
            desc = self._get_skill_description(skill_name)
            if available:
                lines.append(f"- **{skill_name}** — {desc}  `{entry['path']}`")
            else:
                missing = self._get_missing_requirements(meta)
                suffix = f" (unavailable: {missing})" if missing else " (unavailable)"
                lines.append(f"- **{skill_name}** — {desc}{suffix}  `{entry['path']}`")
        return "\n".join(lines)

    def _get_missing_requirements(self, skill_meta: dict) -> str:
        """Get a description of missing requirements."""
        requires = skill_meta.get("requires", {})
        required_bins = requires.get("bins", [])
        required_env_vars = requires.get("env", [])
        return ", ".join(
            [f"CLI: {command_name}" for command_name in required_bins if not shutil.which(command_name)]
            + [f"ENV: {env_name}" for env_name in required_env_vars if not os.environ.get(env_name)]
        )

    def _get_skill_description(self, name: str) -> str:
        """Get the description of a skill from its frontmatter."""
        meta = self.get_skill_metadata(name)
        if meta and meta.get("description"):
            return meta["description"]
        return name

    def _strip_frontmatter(self, content: str) -> str:
        """Remove YAML frontmatter from markdown content."""
        if not content.startswith("---"):
            return content
        match = _STRIP_SKILL_FRONTMATTER.match(content)
        if match:
            return content[match.end():].strip()
        return content

    def _parse_nanobot_metadata(self, raw: object) -> dict:
        """Extract metadata from a frontmatter field."""
        if isinstance(raw, dict):
            data = raw
        elif isinstance(raw, str):
            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                return {}
        else:
            return {}
        if not isinstance(data, dict):
            return {}
        payload = data.get("nanobot", data.get("openclaw", {}))
        return payload if isinstance(payload, dict) else {}

    def _check_requirements(self, skill_meta: dict) -> bool:
        """Check if skill requirements are met (bins, env vars)."""
        requires = skill_meta.get("requires", {})
        required_bins = requires.get("bins", [])
        required_env_vars = requires.get("env", [])
        return all(shutil.which(cmd) for cmd in required_bins) and all(
            os.environ.get(var) for var in required_env_vars
        )

    def _get_skill_meta(self, name: str) -> dict:
        """Get metadata for a skill (cached in frontmatter)."""
        raw_meta = self.get_skill_metadata(name) or {}
        return self._parse_nanobot_metadata(raw_meta.get("metadata"))

    def get_always_skills(self) -> list[str]:
        """Get skills marked as always=true that meet requirements."""
        return [
            entry["name"]
            for entry in self.list_skills(filter_unavailable=True)
            if (meta := self.get_skill_metadata(entry["name"]) or {})
            and (
                self._parse_nanobot_metadata(meta.get("metadata")).get("always")
                or meta.get("always")
            )
        ]

    def get_skill_metadata(self, name: str) -> dict[str, Any] | None:
        """
        Get metadata from a skill's frontmatter.

        Args:
            name: Skill name.

        Returns:
            Metadata dict or None.
        """
        content = self.load_skill(name)
        if not content or not content.startswith("---"):
            return None
        match = _STRIP_SKILL_FRONTMATTER.match(content)
        if not match:
            return None
        try:
            parsed = yaml.safe_load(match.group(1))
        except yaml.YAMLError:
            return None
        if not isinstance(parsed, dict):
            return None
        metadata: dict[str, object] = {}
        for key, value in parsed.items():
            metadata[str(key)] = value
        return metadata