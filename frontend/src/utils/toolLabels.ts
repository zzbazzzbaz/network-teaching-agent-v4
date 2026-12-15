const TOOL_LABEL_MAP: Record<string, string> = {
  inspect_course_files: '解析课表与授课计划文件',
  build_teaching_schedule: '对齐并生成教学日程',
  get_teaching_schedule: '读取课程教学日程',
  update_lesson_schedule: '调整讲次教学安排',
  read_textbook_sections: '查阅谢希仁教材原文',
  search_exam408_questions: '检索 408 历年真题母题',
  generate_lesson_task_draft: '生成本讲预习/复习任务草稿',
  upsert_task_question: '新增或微调单道题目',
  delete_task_question: '删除任务题目并重排',
  update_preview_guide: '更新预习导读卡片',
  publish_lesson_task: '变更任务发布状态',
  get_task_analytics: '汇总班级学情与题目统计',
  get_student_learning_detail: '穿透查询学生个体学情',
  save_preclass_briefing: '生成并保存课前教学简报',
  manage_student_accounts: '管理学生账号名单与密码',
  list_textbook_toc: '浏览教材章节目录树',
  read_textbook_section: '精读教材小节原文',
  search_textbook: '检索教材知识点',
  search_practice_questions: '检索同类 408 变式题',
  quiz_student: '生成随堂单题检测卡',
  mark_mistake_resolved: '解锁错题已订正通关状态',
}

export function getToolLabel(toolName: string): string {
  return TOOL_LABEL_MAP[toolName] || toolName
}
