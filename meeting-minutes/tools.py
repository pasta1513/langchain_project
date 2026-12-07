import json

from langchain_core.tools import tool
from typing import Optional
from datetime import date
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select, func

from schemas.meeting_schema import MeetingCreate, TodoCreate, MeetingRead, TodoRead
from connection import SessionLocal
from models.meeting_model import Meeting, MeetingAttendee, TodoItem

# 인자 스키마를 사용하는 이유
# 중첩 구조, 여러 필드 동시 검증, 스키마를 다른 곳에서도 사용 가능
@tool(args_schema=MeetingCreate)
def create_meeting(title: str, meeting_date: date,
                   attendees: list[str], decision: str, raw_text: str,
                   todoitems: Optional[list[TodoCreate]] = None,
                   next_meeting: Optional[date] = None) -> str:
    '''
        회의록 원문을 구조화하여 한 번에 추출하여 저장한다.
        저장된 회의 id를 반환한다.
    '''
    todoitems = todoitems or []

    with SessionLocal() as db:
        try:
            meeting = Meeting(title=title, meeting_date=meeting_date, decision=decision,
                              raw_text=raw_text, next_meeting=next_meeting)
            db.add(meeting)
            db.flush()

            db.add_all([MeetingAttendee(meeting_id=meeting.id, username=name) for name in attendees])
            db.flush()

            db.add_all([TodoItem(meeting_id=meeting.id, task=todo.task,
                             assignee_name=todo.assignee_name, due_date=todo.due_date) for todo in todoitems])
            
            result = (f'회의록 저장 완료 (id={meeting.id}, {title}, {meeting_date}, '
                      f'참석 {len(attendees)}명, 할 일 {len(todoitems)}건)')
            db.commit()
        except IntegrityError as e:
            db.rollback()
            return f'회의록 저장 실패: {e.orig}'
        
    return result

@tool(parse_docstring=True)
def add_todo(meeting_id: int,
             task: str,
             assignee_name: Optional[str] = None,
             due_date: Optional[date] = None) -> str:
    '''
        기존 회의록에 할 일을 하나 추가한다.
        회의 id를 모르면 먼저 search_meeting으로 찾는다.

        Args:
            meeting_id: 할 일을 추가할 회의의 id.
            task: 할 일 내용. ex) 로그인 버그 수정
            assignee_name: 담당자 이름. 반드시 해당 회의의 참석자 중 한 명이어야 한다.
                담당자가 없으면 null.
            due_date: 마감일. YYYY-MM-DD 형식. 없으면 null.
    '''

@tool(parse_docstring=True)
def get_meeting(meeting_id: int) -> str:
    '''
        회의 하나의 상세 내용(참석자, 결정사항, 할 일 목록과 각 할 일의 id, 다음 회의 날짜)을 반환한다.
        회의 id를 모르면 먼저 search_meeting으로 찾는다.

        Args:
            meeting_id: 조회할 회의의 id.
    '''
    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            return f'id={meeting_id}인 회의가 없습니다. search_meeting으로 찾아보세요.'

        attendees = db.scalars(
            select(MeetingAttendee.username).where(MeetingAttendee.meeting_id == meeting_id)
        ).all()
        todos = db.scalars(
            select(TodoItem).where(TodoItem.meeting_id == meeting_id)
        ).all()

        result = MeetingRead(
            id=meeting.id, title=meeting.title, meeting_date=meeting.meeting_date,
            attendees=list(attendees), decision=meeting.decision, raw_text=meeting.raw_text,
            next_meeting=meeting.next_meeting,
            todoitems=[TodoRead(id=t.id, task=t.task,
                                assignee_name=t.assignee_name,
                                due_date=t.due_date) for t in todos],
        )

    return result.model_dump_json()

@tool(parse_docstring=True)
def search_meeting(title: Optional[str] = None,
                   date_from: Optional[date] = None,
                   date_to: Optional[date] = None,
                   attendees_name: Optional[list[str]] = None) -> str:
    '''
        조건에 맞는 회의 목록(id, 제목, 날짜)을 반환한다.
        회의 id를 모를 때 가장 먼저 사용한다. 상세 내용은 get_meeting으로 조회한다.
        모든 조건을 비우면 전체 회의 목록을 반환한다.

        Args:
            title: 제목 검색 키워드. 부분 일치로 검색한다. ex) '주간'
            date_from: 이 날짜 이후의 회의만 조회한다(해당 날짜 포함). YYYY-MM-DD 형식.
            date_to: 이 날짜 이전의 회의만 조회한다(해당 날짜 포함). YYYY-MM-DD 형식.
            attendees_name: 참석자 이름 목록. 여러 명을 넣으면 전원이 참석한 회의만 조회한다.
                ex) ['김팀장', '이대리']
    '''
    stmt = select(Meeting.id, Meeting.title, Meeting.meeting_date)

    if title:
        stmt = stmt.where(Meeting.title.contains(title))
    if date_from:
        stmt = stmt.where(Meeting.meeting_date >= date_from)
    if date_to:
        stmt = stmt.where(Meeting.meeting_date <= date_to)
    for name in attendees_name or []:
        # 검색하는 이름이 참여자로 있는 MeetingAttendee 테이블의 meeting_id를 찾아서 Meeting에서 선택
        stmt = stmt.where(Meeting.id.in_(
            select(MeetingAttendee.meeting_id).where(MeetingAttendee.username == name)
        ))

    stmt = stmt.order_by(Meeting.meeting_date.desc())

    with SessionLocal() as db:
        rows = db.execute(stmt).all()

    if not rows:
        return '조건에 맞는 회의록이 없습니다.'

    # json.dumps로 date 처리가 안 돼서 isoformat()으로 따로 처리
    meetings = [{'id':r.id, 'title':r.title, 'meeting_date':r.meeting_date.isoformat()}
                for r in rows]

    # ensure_ascii=False: 한글 출력
    return json.dumps(meetings, ensure_ascii=False)

@tool(parse_docstring=True)
def search_todo(assignee_name: str) -> str:
    '''
        한 사람이 담당한 할 일 목록을 모든 회의에 걸쳐 반환한다.
        각 할 일의 id, 내용, 마감일과 그 할 일이 나온 회의의 제목, 날짜를 포함한다.

        Args:
            assignee_name: 담당자 이름. ex) 이대리
    '''
    stmt = (
        select(TodoItem.id, TodoItem.task, TodoItem.due_date,
                Meeting.title, Meeting.meeting_date)
        .join(Meeting, TodoItem.meeting_id == Meeting.id)
        .where(TodoItem.assignee_name == assignee_name)
        .order_by(TodoItem.due_date.is_(None), TodoItem.due_date.desc())
    )

    with SessionLocal() as db:
        rows = db.execute(stmt).all()

    if not rows:
        return f'{assignee_name}가 담당 중인 할 일이 없습니다.'

    todos = [{
            'id':r.id,
            'task': r.task,
            'due_date': r.due_date.isoformat() if r.due_date else None,
            'meeting_title':r.title,
            'meeting_date':r.meeting_date.isoformat()
        } for r in rows]

    return json.dumps(todos, ensure_ascii=False)

@tool(parse_docstring=True)
def update_meeting(meeting_id: int,
                   title: Optional[str] = None,
                   decision: Optional[str] = None,
                   meeting_date: Optional[date] = None,
                   next_meeting: Optional[date] = None) -> str:
    '''
        회의의 기본 정보(제목, 결정사항, 회의 날짜, 다음 회의 날짜)를 수정한다.
        바꿀 항목만 값을 넣고 나머지는 비워 둔다. 할 일은 update_todo로 수정한다.

        Args:
            meeting_id: 수정할 회의의 id.
            title: 새 회의 제목.
            decision: 새 결정사항. 기존 내용을 통째로 대체한다.
            meeting_date: 새 회의 날짜. YYYY-MM-DD 형식.
            next_meeting: 새 다음 회의 날짜. YYYY-MM-DD 형식.
    '''
    updates = {
        'title': title,
        'decision': decision,
        'meeting_date': meeting_date,
        'next_meeting': next_meeting
    }
    # 받은 값 중에 값이 있는 것만 골라서 dict
    updates = {k: v for k, v in updates.items() if v is not None}
    if not updates:
        return '수정할 사항이 없습니다. 바꿀 값을 하나 이상 넣어주세요.'

    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            return f'id={meeting_id}인 회의가 없습니다. search_meeting으로 찾아보세요.'

        changes = []
        unchanged = []  # 입력값은 있는데 이전 값과 동일
        for k, v in updates.items():
            origin_value = getattr(meeting, k)
            if v == origin_value:
                unchanged.append(k)
                continue
            setattr(meeting, k, v)
            changes.append(f'{k}: {origin_value} → {v}')

        if not changes:
            return (f'id={meeting_id} 회의에서 변경된 내용이 없습니다.'
                        f' (기존 값과 모두 동일: {', '.join(unchanged)})')
        db.commit()

    result = f'id={meeting_id} 회의가 수정되었습니다.\n' + ', '.join(changes)
    if unchanged:
        result += '\n기존 값과 동일하여 수정되지 않았습니다: ' + ', '.join(unchanged)
    return result

def describe_update_meeting(tool_call, state, runtime) -> str:
    args = tool_call['args']
    with SessionLocal() as db:
        meeting = db.get(Meeting, args['meeting_id'])
        if meeting is None:
            return f'회의록 수정 불가: id={args['meeting_id']} 존재하지 않습니다.'

        changes, unchanged = [], []
        for k in ('title', 'decision', 'meeting_date', 'next_meeting'):
            old = getattr(meeting, k)
            new = args.get(k)
            if new is None:
                continue
            if str(old) == str(new):
                unchanged.append(k)
            else:
                changes.append(f'{k}: {old} → {new}')
    lines = [f'회의록 수정: [{meeting.id}] {meeting.title}({meeting.meeting_date})', *changes]
    if not changes:
        return f'id={meeting.id} 회의록에 대해 수정할 내용이 없습니다. (기존값과 동일 혹은 입력값 없음)'
    if unchanged:
        lines.append(f'기존 값과 동일하여 수정되지 않았습니다: {', '.join(unchanged)}')
    return '\n'.join(lines)

@tool(parse_docstring=True)
def update_todo(todo_id: int,
                task: Optional[str] = None,
                assignee_name: Optional[str] = None,
                due_date: Optional[date] = None) -> str:
    '''
        할 일 하나를 수정한다. 바꿀 항목만 값을 넣고 나머지는 비워 둔다.
        할 일 id는 get_meeting이나 search_todo로 확인한다.

        Args:
            todo_id: 수정할 할 일의 id.
            task: 새 할 일 내용.
            assignee_name: 새 담당자 이름. 반드시 해당 회의의 참석자 중 한 명이어야 한다.
            due_date: 새 마감일. YYYY-MM-DD 형식.
    '''
    updates = {
        'task': task,
        'assignee_name': assignee_name,
        'due_date': due_date
    }
    updates = {k: v for k, v in updates.items() if v is not None}
    if not updates:
        return '수정할 사항이 없습니다. 바꿀 값을 하나 이상 입력해주세요.'

    with SessionLocal() as db:
        todo = db.get(TodoItem, todo_id)
        if todo is None:
            return f'id={todo_id}인 할 일이 없습니다. search_todo로 찾아보세요.'

        changes, unchanged = [], []
        for k, v in updates.items():
            origin_value = getattr(todo, k)
            if v == origin_value:
                unchanged.append(k)
                continue
            setattr(todo, k, v)
            changes.append((f'{k}: {origin_value} → {v}'))

        if not changes:
            return (f'id={todo_id} 할 일에서 변경된 내용이 없습니다.'
                    + f' (기존 값과 모두 동일: {', '.join(unchanged)})')
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return f'{assignee_name} 은(는) 해당 회의의 참석자가 아닙니다. get_meeting으로 확인하세요.'

    result = f'id={todo_id} 할 일이 수정되었습니다.\n' + ', '.join(changes)
    if unchanged:
        result += '\n기존 값과 동일하여 수정되지 않았습니다: ' + ', '.join(unchanged)
    return result

def describe_update_todo(tool_call, state, runtime) -> str:
    args = tool_call['args']
    with SessionLocal() as db:
        todo = db.get(TodoItem, args['todo_id'])
        if todo is None:
            return f'할 일 수정 불가: id={args['todo_id']} 존재하지 않습니다.'

        changes, unchanged = [], []
        for k in ('task', 'assignee_name', 'due_date'):
            old = getattr(todo, k)
            new = args.get(k)
            if new is None:
                continue
            if str(old) == str(new):
                unchanged.append(k)
            else:
                changes.append(f'{k}: {old} → {new}')
    lines = [f'할 일 수정: [{todo.id}] {todo.task} ({todo.assignee_name})', *changes]
    if not changes:
        return f'id={todo.id} 할 일에 대해 수정할 내용이 없습니다. (기존값과 동일 혹은 입력값 없음)'
    if unchanged:
        lines.append(f'기존 값과 동일하여 수정되지 않았습니다: {', '.join(unchanged)}')
    return '\n'.join(lines)

@tool(parse_docstring=True)
def delete_meeting(meeting_id: int) -> str:
    '''
        회의록 하나를 삭제한다. 해당 회의의 참석자와 할 일도 모두 함께 삭제된다.
        되돌릴 수 없으므로 삭제할 회의록의 제목과 날짜를 먼저 확인한다.

        Args:
            meeting_id: 삭제할 회의록의 id.
    '''
    with SessionLocal() as db:
        meeting = db.get(Meeting, meeting_id)
        if meeting is None:
            return f'id={meeting_id}인 회의록이 없습니다. search_meeting으로 찾아보세요.'

        db.delete(meeting)
        db.commit()

    return f'id={meeting_id}인 회의록이 삭제되었습니다.'

def describe_delete_meeting(tool_call, state, runtime) -> str:
    args = tool_call['args']
    with SessionLocal() as db:
        meeting = db.get(Meeting, args['meeting_id'])
        if meeting is None:
            return f'회의록 삭제 불가: id={args['meeting_id']} 존재하지 않습니다.'

        attendees = db.scalar(select(func.count()).where(MeetingAttendee.meeting_id == meeting.id))
        todos = db.scalar(select(func.count()).where(TodoItem.meeting_id == meeting.id))
        return (f'회의록 삭제: [{meeting.id}] {meeting.title}({meeting.meeting_date})'
                + f'\n참석자: {attendees} 명, 할 일 수: {todos} 건'
                + f'\n되돌릴 수 없습니다. 해당 회의록을 삭제하시겠습니까?')

@tool(parse_docstring=True)
def delete_todo(todo_id: int) -> str:
    '''
        할 일 하나만 삭제한다. 회의록과 다른 할 일은 그대로 남는다.

        Args:
            todo_id: 삭제할 할 일의 id.
    '''
    with SessionLocal() as db:
        todo = db.get(TodoItem, todo_id)
        if todo is None:
            return f'id={todo_id}인 할 일이 없습니다. search_todo로 찾아보세요.'

        db.delete(todo)
        db.commit()

    return f'id={todo_id}인 할 일이 삭제되었습니다.'

def describe_delete_todo(tool_call, state, runtime) -> str:
    args = tool_call['args']
    with SessionLocal() as db:
        todo = db.get(TodoItem, args['todo_id'])
        if todo is None:
            return f'할 일 삭제 불가: id={args['todo_id']} 존재하지 않습니다.'

        return (f'할 일 삭제: [{todo.id}] {todo.task}({todo.assignee_name}/{todo.due_date})'
                + f'\n되돌릴 수 없습니다. 해당 할 일을 삭제하시겠습니까?')

# if __name__ == '__main__':
#     base = {'title': '주간 회의', 'meeting_date': '2026-12-01',
#             'attendees': ['김팀장', '이대리'], 'decision': '배포일 12/10 확정', 'raw_text': '...'}
#     # **를 붙이는 이유: 딕셔너리를 unpacking해서 각각의 키와 값을 함수의 키워드 인자로 전달하기 위해
#     print(create_meeting.invoke({**base, 'todoitems': [
#         {'task': '버그 수정', 'assignee_name': '이대리', 'due_date': '2026-12-05'}]}))
#     print(create_meeting.invoke(base))
#     # create_meeting.func: @tool이 감싸기 전의 원래 함수
#     # 참석자가 아닌 담당자 배정 & 검증 테스트 없으니 무결성 에러
#     print(create_meeting.func(
#         title='실패 테스트', meeting_date=date(2026, 12, 1),
#         attendees=['김팀장'], decision='테스트', raw_text='...',
#         todoitems=[TodoCreate(task='버그 수정', assignee_name='최과장')]
#     )
# 
#     print(get_meeting.invoke({'meeting_id': 2}))
# 
#     print(search_meeting.invoke({}))
#     print(search_meeting.invoke({'attendees_name': ['이대리']}))
#     print(search_meeting.invoke({'title': '주간', 'attendees_name': ['이대리', '박사원']}))

#     print(search_todo.invoke({'assignee_name': '이대리'}))
# )