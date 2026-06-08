"""HTML 处理工具 - HTML模板填充、PDF转换、页数检测"""

import os
import re
from pathlib import Path
from typing import Optional, Dict, Any
from jinja2 import Template
from io import BytesIO
import json
import html

try:
    from PyPDF2 import PdfReader
except ImportError:
    from pypdf import PdfReader

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER

from ..config import settings


class HTMLHandler:
    """HTML 处理工具 - 管理模板、PDF转换等"""
    
    # 完整交互式 HTML 简历模板（与 prompts.py 中的模板一致，已适配 Jinja2 语法）
    DEFAULT_TEMPLATE = """<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ name }} - 中文简历</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: "Microsoft YaHei", "SimSun", Arial, sans-serif;
            line-height: 1.4;
            color: #333;
            background-color: #f5f5f5;
            padding: 10px;
        }

        .resume-container {
            width: 210mm;
            height: 297mm;
            margin: 0 auto;
            background-color: white;
            padding: 15mm;
            box-shadow: 0 0 10px rgba(0,0,0,0.1);
            overflow: hidden;
        }

        .header {
            text-align: center;
            margin-bottom: 3mm;
            padding-bottom: 4mm;
        }

        .name {
            font-size: 24px;
            font-weight: bold;
            margin-bottom: 8px;
            color: #333;
        }

        .contact-info {
            display: flex;
            justify-content: center;
            gap: 20px;
            flex-wrap: wrap;
            font-size: 13px;
            color: #666;
        }

        .contact-item {
            display: flex;
            align-items: center;
            gap: 4px;
        }

        .contact-icon {
            font-size: 13px;
            font-weight: normal;
            color: #666;
        }

        .contact-icon.email {
            font-size: 13px;
        }

        .contact-icon.wechat {
            filter: grayscale(100%);
            font-size: 14px;
        }

        .section {
            margin-bottom: 3mm;
            position: relative;
        }

        .section-title {
            font-size: 16px;
            font-weight: bold;
            margin-bottom: 8px;
            border-bottom: 1px solid #000;
            padding-bottom: 4px;
            color: #333;
            position: relative;
        }

        .section-title::after {
            content: '';
            position: absolute;
            bottom: 0;
            left: 0;
            right: 0;
            height: 1px;
            background-color: #000;
        }

        .section-title.editable {
            border: 1px solid transparent;
            padding: 2px;
            border-radius: 2px;
            transition: all 0.3s ease;
        }

        .section-title.editable:hover {
            background-color: #f0f0f0;
        }

        .section-title.editable:focus {
            outline: none;
            border-color: #007bff;
            background-color: #fff;
        }

        .section-controls {
            position: absolute;
            top: 2px;
            right: 2px;
            display: none;
            gap: 4px;
        }

        .section:hover .section-controls {
            display: flex;
        }

        .education-item, .experience-item, .award-item {
            margin-bottom: 1px;
            position: relative;
            border: 1px solid transparent;
            padding: 4px;
            border-radius: 4px;
            transition: all 0.3s ease;
        }

        .education-item.draggable, .experience-item.draggable {
            cursor: move;
        }

        .education-item:hover, .experience-item:hover {
            background-color: #f8f9fa;
        }

        .education-item.dragging, .experience-item.dragging {
            opacity: 0.5;
            transform: rotate(5deg);
        }

        .item-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 3px;
        }

        .item-title {
            font-weight: bold;
            font-size: 13px;
            color: #333;
        }

        .item-location {
            color: #666;
            font-size: 12px;
        }

        .item-date {
            color: #666;
            font-size: 12px;
            text-align: right;
        }

        .item-subtitle {
            color: #666;
            margin-bottom: 3px;
            font-size: 12px;
        }

        .item-description {
            margin-bottom: 4px;
            font-size: 12px;
        }

        .item-list {
            margin-left: 12px;
            margin-bottom: 6px;
        }

        .item-list li {
            margin-bottom: 2px;
            list-style-type: disc;
            font-size: 12px;
            line-height: 1.3;
        }

        .skills-list {
            margin-left: 12px;
        }

        .skills-list li {
            margin-bottom: 3px;
            list-style-type: disc;
            font-size: 12px;
            position: relative;
        }

        .skills-list li:hover .line-controls {
            display: inline-flex;
        }

        .misc-list {
            margin-left: 12px;
        }

        .misc-list li {
            margin-bottom: 3px;
            list-style-type: disc;
            font-size: 12px;
            position: relative;
        }

        .misc-list li:hover .line-controls {
            display: inline-flex;
        }

        .project-tech {
            font-style: italic;
            color: #666;
            font-size: 12px;
        }

        .project-desc {
            margin: 3px 0;
            font-size: 12px;
        }

        .editable {
            border: 1px solid transparent;
            padding: 1px;
            border-radius: 2px;
            transition: all 0.3s ease;
        }

        .editable:hover {
            background-color: #f0f0f0;
        }

        .editable:focus {
            outline: none;
            border-color: #007bff;
            background-color: #fff;
        }

        .edit-btn {
            position: fixed;
            top: 10px;
            right: 10px;
            background-color: #007bff;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            z-index: 1000;
        }

        .edit-btn:hover {
            background-color: #0056b3;
        }

        .save-btn {
            position: fixed;
            top: 10px;
            right: 100px;
            background-color: #28a745;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            display: none;
            z-index: 1000;
        }

        .save-btn:hover {
            background-color: #1e7e34;
        }

        .award-row {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 3px;
        }

        .award-left {
            flex: 1;
        }

        .award-right {
            color: #666;
            font-size: 12px;
            text-align: right;
        }

        .item-controls {
            position: absolute;
            top: 2px;
            right: 2px;
            display: none;
            gap: 4px;
        }

        .education-item:hover .item-controls, .experience-item:hover .item-controls {
            display: flex;
        }

        .control-btn {
            background: #007bff;
            color: white;
            border: none;
            width: 20px;
            height: 20px;
            border-radius: 3px;
            font-size: 10px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .control-btn:hover {
            background: #0056b3;
        }

        .control-btn.delete {
            background: #dc3545;
        }

        .control-btn.delete:hover {
            background: #c82333;
        }

        .control-btn.add-line {
            background: #28a745;
        }

        .control-btn.add-line:hover {
            background: #1e7e34;
        }

        .line-controls {
            display: none;
            margin-left: 4px;
            gap: 2px;
        }

        .education-details li:hover .line-controls, .item-list li:hover .line-controls {
            display: inline-flex;
        }

        .line-btn {
            background: #6c757d;
            color: white;
            border: none;
            width: 16px;
            height: 16px;
            border-radius: 2px;
            font-size: 8px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .line-btn:hover {
            background: #5a6268;
        }

        .line-btn.add {
            background: #28a745;
        }

        .line-btn.add:hover {
            background: #1e7e34;
        }

        .line-btn.delete {
            background: #dc3545;
        }

        .line-btn.delete:hover {
            background: #c82333;
        }

        .add-section-btn {
            background: #28a745;
            color: white;
            border: none;
            padding: 6px 12px;
            border-radius: 4px;
            font-size: 11px;
            cursor: pointer;
            margin-top: 8px;
            display: none;
        }

        .add-section-btn:hover {
            background: #1e7e34;
        }

        .section.edit-mode .add-section-btn {
            display: inline-block;
        }

        .drag-placeholder {
            border: 2px dashed #007bff;
            background-color: #f8f9fa;
            margin: 4px 0;
            height: 60px;
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: #007bff;
            font-size: 12px;
        }

        .education-main {
            flex: 1;
            font-size: 13px;
        }

        .education-location-date {
            white-space: nowrap;
            font-size: 12px;
            color: #666;
        }

        .education-details {
            margin-left: 12px;
            margin-top: 3px;
        }

        .education-details li {
            margin-bottom: 2px;
            list-style-type: disc;
            font-size: 12px;
            line-height: 1.3;
        }

        /* 打印样式 */
        @media print {
            body {
                background-color: white;
                padding: 0;
            }
            
            .resume-container {
                width: 210mm;
                height: 297mm;
                box-shadow: none;
                margin: 0;
                padding: 15mm;
            }
            
            .edit-btn, .save-btn, .item-controls, .add-section-btn {
                display: none !important;
            }
        }

        @media (max-width: 800px) {
            .resume-container {
                width: 100%;
                height: auto;
                padding: 20px;
            }
            
            .contact-info {
                flex-direction: column;
                align-items: center;
                gap: 8px;
            }
            
            .item-header {
                flex-direction: column;
                align-items: flex-start;
            }

            .award-row {
                flex-direction: column;
            }
        }
    </style>
</head>
<body>
    <button class="edit-btn" onclick="toggleEdit()">编辑模式</button>
    <button class="save-btn" onclick="saveChanges()">保存更改</button>

    <div class="resume-container">
        <div class="header">
            <div class="name editable" contenteditable="false">{{ name }}</div>
            <div class="contact-info">
                <div class="contact-item">
                    <span class="contact-icon email">Email：</span>
                    <span class="editable" contenteditable="false">{{ email }}</span>
                </div>
                <div class="contact-item">
                    <span class="contact-icon">Phone：</span>
                    <span class="editable" contenteditable="false">{{ phone }}</span>
                </div>
            </div>
        </div>

        <div class="section">
            <div class="section-title editable" contenteditable="false">教育背景</div>
            {% for edu in education %}
            <div class="education-item" draggable="true">
                <div class="item-controls">
                    <button class="control-btn add-line" onclick="addEducationItem()" title="添加教育经历">+</button>
                    <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                </div>
                <div class="item-header">
                    <div class="education-main">
                        <span class="item-title editable" contenteditable="false">{{ edu.school }}</span><span class="editable" contenteditable="false">{{ edu.detail }}</span>
                    </div>
                    <div class="education-location-date">
                        <span class="item-location editable" contenteditable="false">{{ edu.location }}</span><span class="editable" contenteditable="false">{{ edu.date }}</span>
                    </div>
                </div>
                <ul class="education-details">
                    {% for line in edu.lines %}
                    <li class="editable" contenteditable="false">{{ line }}
                        <span class="line-controls">
                            <button class="line-btn add" onclick="addEducationLine(this)" title="添加行">+</button>
                            <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                        </span>
                    </li>
                    {% endfor %}
                </ul>
            </div>
            {% endfor %}
        </div>

        <div class="section" id="intern-section">
            <div class="section-title editable" contenteditable="false">实习/工作经历</div>
            {% for exp in experiences %}
            <div class="experience-item" draggable="true">
                <div class="item-controls">
                    <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                </div>
                <div class="item-header">
                    <div class="education-main">
                        <span class="item-title editable" contenteditable="false">{{ exp.title }}</span>
                    </div>
                    <div class="education-location-date">
                        <span class="item-location editable" contenteditable="false">{{ exp.location }}</span><span class="editable" contenteditable="false">{{ exp.date }}</span>
                    </div>
                </div>
                <ul class="education-details">
                    {% for line in exp.lines %}
                    <li class="editable" contenteditable="false">{{ line }}
                        <span class="line-controls">
                            <button class="line-btn add" onclick="addLine(this)" title="添加行">+</button>
                            <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                        </span>
                    </li>
                    {% endfor %}
                </ul>
            </div>
            {% endfor %}
            <button class="add-section-btn" onclick="addInternItem()">+ 添加实习经历</button>
        </div>

        <div class="section" id="project-section">
            <div class="section-title editable" contenteditable="false">项目经历</div>
            {% for proj in projects %}
            <div class="experience-item" draggable="true">
                <div class="item-controls">
                    <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                </div>
                <div class="item-header">
                    <div class="education-main">
                        <div class="item-title editable" contenteditable="false">{{ proj.name }}</div>
                    </div>
                    <div class="education-location-date">
                        <span class="item-location editable" contenteditable="false">{{ proj.location }}</span><span class="editable" contenteditable="false">{{ proj.date }}</span>
                    </div>
                </div>
                <div class="project-tech editable" contenteditable="false">{{ proj.tech }}</div>
                {% if proj.description %}
                <div class="project-desc editable" contenteditable="false">{{ proj.description }}</div>
                {% endif %}
                <ul class="item-list">
                    {% for line in proj.lines %}
                    <li class="editable" contenteditable="false">{{ line }}
                        <span class="line-controls">
                            <button class="line-btn add" onclick="addLine(this)" title="添加行">+</button>
                            <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                        </span>
                    </li>
                    {% endfor %}
                </ul>
            </div>
            {% endfor %}
            <button class="add-section-btn" onclick="addProjectItem()">+ 添加项目经历</button>
        </div>

        <div class="section">
            <div class="section-title editable" contenteditable="false">专业技能</div>
            <div class="section-controls">
                <button class="control-btn delete" onclick="deleteSection(this)" title="删除整个技能模块">×</button>
            </div>
            <ul class="skills-list">
                {% for skill in skills %}
                <li class="editable" contenteditable="false">{{ skill }}
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addSkillLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
                {% endfor %}
            </ul>
        </div>

        <div class="section">
            <div class="section-title editable" contenteditable="false">其他</div>
            <ul class="misc-list">
                {% for item in misc %}
                <li class="editable" contenteditable="false">{{ item }}
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addMiscLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
                {% endfor %}
            </ul>
        </div>
    </div>

    <script>
        let isEditMode = false;
        let draggedElement = null;

        function toggleEdit() {
            isEditMode = !isEditMode;
            const editableElements = document.querySelectorAll('.editable');
            const editBtn = document.querySelector('.edit-btn');
            const saveBtn = document.querySelector('.save-btn');
            const sections = document.querySelectorAll('.section');

            editableElements.forEach(element => {
                element.contentEditable = isEditMode;
                if (isEditMode) {
                    element.style.backgroundColor = '#f8f9fa';
                    element.style.border = '1px dashed #007bff';
                } else {
                    element.style.backgroundColor = '';
                    element.style.border = '1px solid transparent';
                }
            });

            sections.forEach(section => {
                if (isEditMode) {
                    section.classList.add('edit-mode');
                } else {
                    section.classList.remove('edit-mode');
                }
            });

            if (isEditMode) {
                editBtn.textContent = '退出编辑';
                editBtn.style.backgroundColor = '#dc3545';
                saveBtn.style.display = 'block';
                enableDragging();
            } else {
                editBtn.textContent = '编辑模式';
                editBtn.style.backgroundColor = '#007bff';
                saveBtn.style.display = 'none';
                disableDragging();
            }
        }

        function enableDragging() {
            const draggableItems = document.querySelectorAll('.experience-item[draggable="true"], .education-item[draggable="true"]');
            
            draggableItems.forEach(item => {
                item.classList.add('draggable');
                
                item.addEventListener('dragstart', function(e) {
                    draggedElement = this;
                    this.classList.add('dragging');
                    e.dataTransfer.effectAllowed = 'move';
                });

                item.addEventListener('dragend', function(e) {
                    this.classList.remove('dragging');
                    draggedElement = null;
                    document.querySelectorAll('.drag-placeholder').forEach(p => p.remove());
                });

                item.addEventListener('dragover', function(e) {
                    e.preventDefault();
                    e.dataTransfer.dropEffect = 'move';
                    
                    if (draggedElement && draggedElement !== this) {
                        const rect = this.getBoundingClientRect();
                        const midpoint = rect.top + rect.height / 2;
                        
                        document.querySelectorAll('.drag-placeholder').forEach(p => p.remove());
                        
                        const placeholder = document.createElement('div');
                        placeholder.className = 'drag-placeholder';
                        placeholder.textContent = '释放到此处';
                        
                        if (e.clientY < midpoint) {
                            this.parentNode.insertBefore(placeholder, this);
                        } else {
                            this.parentNode.insertBefore(placeholder, this.nextSibling);
                        }
                    }
                });

                item.addEventListener('drop', function(e) {
                    e.preventDefault();
                    if (draggedElement && draggedElement !== this) {
                        const placeholder = document.querySelector('.drag-placeholder');
                        if (placeholder) {
                            placeholder.parentNode.replaceChild(draggedElement, placeholder);
                        }
                    }
                });
            });
        }

        function disableDragging() {
            const draggableItems = document.querySelectorAll('.experience-item, .education-item');
            draggableItems.forEach(item => {
                item.classList.remove('draggable');
            });
        }

        function deleteItem(button) {
            if (confirm('确定要删除这个项目吗？')) {
                button.closest('.experience-item, .education-item').remove();
            }
        }

        function addEducationItem() {
            const template = `
                <div class="education-item" draggable="true">
                    <div class="item-controls">
                        <button class="control-btn add-line" onclick="addEducationItem()" title="添加教育经历">+</button>
                        <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                    </div>
                    <div class="item-header">
                        <div class="education-main">
                            <span class="item-title editable" contenteditable="${isEditMode}">新学校</span><span class="editable" contenteditable="${isEditMode}">, 学院 专业 (学位)</span>
                        </div>
                        <div class="education-location-date">
                            <span class="item-location editable" contenteditable="${isEditMode}">地点</span><span class="editable" contenteditable="${isEditMode}">, 开始时间-结束时间</span>
                        </div>
                    </div>
                    <ul class="education-details">
                        <li class="editable" contenteditable="${isEditMode}">主修课程或详细信息
                            <span class="line-controls">
                                <button class="line-btn add" onclick="addEducationLine(this)" title="添加行">+</button>
                                <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                            </span>
                        </li>
                    </ul>
                </div>
            `;
            
            const section = document.querySelector('.section');
            section.insertAdjacentHTML('beforeend', template);
            
            if (isEditMode) {
                enableDragging();
            }
        }

        function addEducationLine(button) {
            const template = `
                <li class="editable" contenteditable="${isEditMode}">新增信息
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addEducationLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
            `;
            
            const listItem = button.closest('li');
            listItem.insertAdjacentHTML('afterend', template);
        }

        function addLine(button) {
            const template = `
                <li class="editable" contenteditable="${isEditMode}">新增内容
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
            `;
            
            const listItem = button.closest('li');
            listItem.insertAdjacentHTML('afterend', template);
        }

        function deleteLine(button) {
            const listItem = button.closest('li');
            const list = listItem.parentElement;
            
            if (list.children.length > 1) {
                if (confirm('确定要删除这一行吗？')) {
                    listItem.remove();
                }
            } else {
                alert('至少需要保留一行内容');
            }
        }

        function addInternItem() {
            const template = `
                <div class="experience-item" draggable="true">
                    <div class="item-controls">
                        <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                    </div>
                    <div class="item-header">
                        <div>
                            <div class="item-title editable" contenteditable="${isEditMode}">新公司名称</div>
                        </div>
                        <div class="item-date editable" contenteditable="${isEditMode}">开始时间 – 结束时间</div>
                    </div>
                    <div class="item-subtitle editable" contenteditable="${isEditMode}">职位　上级：姓名</div>
                    <div class="item-description editable" contenteditable="${isEditMode}">工作描述</div>
                    <ul class="item-list">
                        <li class="editable" contenteditable="${isEditMode}">工作成果1</li>
                        <li class="editable" contenteditable="${isEditMode}">工作成果2</li>
                    </ul>
                </div>
            `;
            
            const section = document.getElementById('intern-section');
            const addBtn = section.querySelector('.add-section-btn');
            addBtn.insertAdjacentHTML('beforebegin', template);
            
            if (isEditMode) {
                enableDragging();
            }
        }

        function addProjectItem() {
            const template = `
                <div class="experience-item" draggable="true">
                    <div class="item-controls">
                        <button class="control-btn delete" onclick="deleteItem(this)" title="删除">×</button>
                    </div>
                    <div class="item-header">
                        <div class="education-main">
                            <div class="item-title editable" contenteditable="${isEditMode}">新项目名称</div>
                        </div>
                        <div class="education-location-date">
                            <span class="item-location editable" contenteditable="${isEditMode}">地点</span><span class="editable" contenteditable="${isEditMode}">, 开始时间 – 结束时间</span>
                        </div>
                    </div>
                    <div class="project-tech editable" contenteditable="${isEditMode}">技术栈　项目类型</div>
                    <div class="project-desc editable" contenteditable="${isEditMode}">项目描述</div>
                    <ul class="item-list">
                        <li class="editable" contenteditable="${isEditMode}">项目亮点1
                            <span class="line-controls">
                                <button class="line-btn add" onclick="addLine(this)" title="添加行">+</button>
                                <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                            </span>
                        </li>
                        <li class="editable" contenteditable="${isEditMode}">项目亮点2
                            <span class="line-controls">
                                <button class="line-btn add" onclick="addLine(this)" title="添加行">+</button>
                                <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                            </span>
                        </li>
                    </ul>
                </div>
            `;
            
            const section = document.getElementById('project-section');
            const addBtn = section.querySelector('.add-section-btn');
            addBtn.insertAdjacentHTML('beforebegin', template);
            
            if (isEditMode) {
                enableDragging();
            }
        }

        function addSkillLine(button) {
            const template = `
                <li class="editable" contenteditable="${isEditMode}">新技能类别：具体技能
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addSkillLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
            `;
            
            const listItem = button.closest('li');
            listItem.insertAdjacentHTML('afterend', template);
        }

        function addMiscLine(button) {
            const template = `
                <li class="editable" contenteditable="${isEditMode}">新信息：详细内容
                    <span class="line-controls">
                        <button class="line-btn add" onclick="addMiscLine(this)" title="添加行">+</button>
                        <button class="line-btn delete" onclick="deleteLine(this)" title="删除行">-</button>
                    </span>
                </li>
            `;
            
            const listItem = button.closest('li');
            listItem.insertAdjacentHTML('afterend', template);
        }

        function deleteSection(button) {
            if (confirm('确定要删除整个技能模块吗？此操作不可恢复。')) {
                button.closest('.section').remove();
            }
        }

        function saveChanges() {
            alert('更改已保存！');
            toggleEdit();
        }

        // 添加键盘快捷键支持
        document.addEventListener('keydown', function(e) {
            if (e.ctrlKey && e.key === 'e') {
                e.preventDefault();
                toggleEdit();
            }
            if (e.ctrlKey && e.key === 's' && isEditMode) {
                e.preventDefault();
                saveChanges();
            }
        });

        // 自动保存功能（可选）
        let autoSaveTimeout;
        document.addEventListener('input', function() {
            if (isEditMode) {
                clearTimeout(autoSaveTimeout);
                autoSaveTimeout = setTimeout(() => {
                    console.log('自动保存...');
                }, 2000);
            }
        });

        // 点击空白区域退出编辑焦点
        document.addEventListener('click', function(e) {
            if (isEditMode && !e.target.classList.contains('editable') && 
                !e.target.classList.contains('edit-btn') && 
                !e.target.classList.contains('save-btn')) {
                document.querySelectorAll('.editable:focus').forEach(el => el.blur());
            }
        });
    </script>
</body>
</html>"""
    
    def __init__(self):
        """初始化HTML处理工具"""
        self.template = Template(self.DEFAULT_TEMPLATE)
        self.resume_dir = settings.resume_output_dir
        self.resume_dir.mkdir(parents=True, exist_ok=True)
    
    def fill_template(self, data: Dict[str, Any]) -> str:
        """使用数据填充 HTML 模板（完整交互式模板）
        
        Args:
            data: 简历数据字典，包含：
                - name: 姓名
                - email: 邮箱
                - phone: 电话
                - education: 教育背景列表
                - experiences: 经历列表
                - projects: 项目列表
                - skills: 技能列表
                - misc: 其他信息列表
         
        Returns:
            填充后的 HTML 字符串
        """
        try:
            # 设置默认值
            data = data or {}
            rendered_html = self.template.render(
                name=data.get('name', '你的大名'),
                email=data.get('email', 'your.email@example.com'),
                phone=data.get('phone', '(86) 123-4567-8900'),
                education=data.get('education', []),
                experiences=data.get('experiences', []),
                projects=data.get('projects', []),
                skills=data.get('skills', []),
                misc=data.get('misc', [])
            )
            return rendered_html
        except Exception as e:
            print(f"模板填充错误: {e}")
            return ""
    
    def extract_html_from_llm_response(self, response: str) -> Optional[str]:
        """从 LLM 回复中提取 HTML 代码块
        
        Args:
            response: LLM 回复文本
            
        Returns:
            提取的 HTML 内容或 None
        """
        # 尝试匹配 ```html ... ``` 代码块
        html_match = re.search(r'```html\s*\n?(.*?)```', response, re.DOTALL)
        if html_match:
            return html_match.group(1).strip()
        
        # 尝试匹配 ``` ... ``` 代码块
        code_match = re.search(r'```\s*\n?(.*?)```', response, re.DOTALL)
        if code_match:
            candidate = code_match.group(1).strip()
            if candidate.startswith('<!DOCTYPE html') or candidate.startswith('<html'):
                return candidate
        
        # 尝试直接匹配 HTML 文档
        doc_match = re.search(r'<!DOCTYPE html>.*?</html>', response, re.DOTALL)
        if doc_match:
            return doc_match.group()
        
        return None
    
    def html_to_pdf(self, html_content: str, filename: Optional[str] = None) -> Optional[str]:
        """将 HTML 转换为 PDF (简化版本 - 提取文本并使用 ReportLab)
        
        Args:
            html_content: HTML 字符串内容
            filename: 输出文件名（可选）
            
        Returns:
            PDF 文件路径或 None
        """
        try:
            if not filename:
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"resume_{timestamp}.pdf"
            
            file_path = self.resume_dir / filename
            
            # 从 HTML 提取文本内容（简化方案）
            # 移除 HTML 标签
            text = re.sub('<[^<]+?>', '', html_content)
            text = html.unescape(text)
            
            # 使用 ReportLab 创建 PDF
            from reportlab.pdfgen import canvas
            from reportlab.lib.units import inch
            
            # 创建 PDF Canvas
            c = canvas.Canvas(str(file_path), pagesize=A4)
            width, height = A4
            
            # 设置字体（ReportLab 默认使用 Helvetica，需要手动处理中文）
            c.setFont("Helvetica", 10)
            
            # 将文本分成行并绘制到 PDF
            lines = text.split('\n')
            y = height - 1 * cm
            
            for line in lines:
                line = line.strip()
                if not line:
                    y -= 0.3 * cm
                    continue
                    
                # 换行处理
                if y < 2 * cm:
                    c.showPage()
                    y = height - 1 * cm
                
                # 绘制文本
                try:
                    c.drawString(1 * cm, y, line[:100])  # 限制单行长度
                except:
                    pass  # 跳过无法编码的字符
                
                y -= 0.4 * cm
            
            # 保存 PDF
            c.save()
            
            print(f"PDF 已保存: {file_path}")
            return str(file_path)
        except Exception as e:
            print(f"HTML 转 PDF 错误: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def get_pdf_page_count(self, pdf_path: str) -> int:
        """获取 PDF 页数
        
        Args:
            pdf_path: PDF 文件路径
            
        Returns:
            页数
        """
        try:
            with open(pdf_path, 'rb') as f:
                pdf = PdfReader(f)
                return len(pdf.pages)
        except Exception as e:
            print(f"获取 PDF 页数错误: {e}")
            return 0
    
    def optimize_html_for_single_page(self, html_content: str, max_attempts: int = 3) -> str:
        """优化 HTML 内容，使其适配单页 PDF
        
        这个函数会尝试缩减内容，确保最终输出为单页
        
        Args:
            html_content: 原始 HTML 内容
            max_attempts: 最大尝试次数
            
        Returns:
            优化后的 HTML 内容
        """
        try:
            # 尝试次数
            attempt = 0
            current_html = html_content
            
            while attempt < max_attempts:
                # 转换为 PDF 并检查页数
                pdf_bytes = HTML(string=current_html).write_pdf()
                
                # 创建临时 PDF 文件进行检查
                from tempfile import NamedTemporaryFile
                with NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                    tmp.write(pdf_bytes)
                    tmp_path = tmp.name
                
                try:
                    page_count = self.get_pdf_page_count(tmp_path)
                    
                    if page_count <= 1:
                        # 已是单页，删除临时文件并返回
                        os.unlink(tmp_path)
                        return current_html
                    
                    # 超过一页，需要优化
                    print(f"当前 {page_count} 页，尝试优化... (尝试 {attempt+1}/{max_attempts})")
                    current_html = self._reduce_html_content(current_html)
                    attempt += 1
                    
                finally:
                    # 清理临时文件
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
            
            return current_html
        except Exception as e:
            print(f"优化 HTML 错误: {e}")
            return html_content
    
    @staticmethod
    def _reduce_html_content(html_content: str) -> str:
        """缩减 HTML 内容以适配单页
        
        优化策略：
        1. 减小字体大小
        2. 减小边距和间距
        3. 缩短描述文本
        """
        import re
        
        # 1. 减小字体大小
        html_content = re.sub(r'font-size:\s*(\d+)px', 
                              lambda m: f'font-size: {int(m.group(1))*0.9}px', 
                              html_content)
        
        # 2. 减小边距
        html_content = re.sub(r'margin-bottom:\s*(\d+)(mm|px)', 
                              lambda m: f'margin-bottom: {int(m.group(1))*0.8}{m.group(2)}', 
                              html_content)
        html_content = re.sub(r'padding:\s*(\d+)(mm|px)', 
                              lambda m: f'padding: {int(m.group(1))*0.8}{m.group(2)}', 
                              html_content)
        
        # 3. 减小行高
        html_content = re.sub(r'line-height:\s*(\d+\.?\d*)', 
                              lambda m: f'line-height: {float(m.group(1))*0.9}', 
                              html_content)
        
        return html_content
    
    def save_html_resume(self, html_content: str, user_id: str, filename: Optional[str] = None) -> str:
        """保存 HTML 简历文件
        
        Args:
            html_content: HTML 内容
            user_id: 用户 ID
            filename: 文件名（可选）
            
        Returns:
            文件路径
        """
        try:
            if not filename:
                from datetime import datetime
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"resume_{user_id}_{timestamp}.html"
            
            file_path = self.resume_dir / filename
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            print(f"HTML 已保存: {file_path}")
            return str(file_path)
        except Exception as e:
            print(f"保存 HTML 错误: {e}")
            return ""
    
    def generate_html_prompt(self, user_data: Dict[str, Any]) -> str:
        """生成让 LLM 使用 prompts.py 模板填充简历的提示词
        
        Args:
            user_data: 用户简历数据
            
        Returns:
            提示词文本
        """
        import json
        
        return f"""请严格按照你的 System Prompt 中【基础 HTML 模板】的要求，使用以下用户数据填充模板。

【要求】
1. **必须**使用 System Prompt 中的完整 HTML 模板，不得修改任何 CSS 样式和 JS 脚本。
2. 只替换模板中的占位文本（如"你的大名"、"复旦大学"、"2023.9-2026.6"等），替换为用户的实际信息。
3. 如果某些字段没有数据，保留模板原有的占位文本。
4. 对于有多条记录的数据（如教育背景、工作经历、项目经历），可以根据实际情况增减对应的 DOM 节点。
5. 教育经历中每条包含：学校、专业详情、地点、时间、详情列表
6. 工作经历中每条包含：公司职位标题、地点、时间、详情列表
7. 项目经历中每条包含：项目名称、地点、时间、技术栈、详情列表
8. **最终输出格式**：将完整的 HTML 代码放在 ````html ... ```` 代码块中输出。

【用户简历数据】
{json.dumps(user_data, ensure_ascii=False, indent=2)}
"""