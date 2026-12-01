from datetime import date
from typing import Optional, Annotated
from pydantic import BaseModel, Field, model_validator

class TodoCreate(BaseModel):
    task: str = Field(description='할 일 내용. ex) 로그인 버그 수정')
    assignee_name: Optional[str] = Field(
        default=None,
        max_length=20,
        description='담당자 이름. 반드시 attendees에 있는 이름과 똑같이 적는다. 담당자가 없다면 null'
    )
    due_date: Optional[date] = Field(
        default=None,
        description='마감일. YYYY-MM-DD 형식. 금요일 같은 상대 표현은 회의날을 기준으로 계산한다.'
    )

class TodoRead(BaseModel):
    id: int
    task: str
    assignee_name: Optional[str]
    due_date: Optional[date]

class MeetingCreate(BaseModel):
    title: str = Field(
        max_length=100,
        description='회의 제목. ex) 주간 회의'
    )
    meeting_date: date = Field(description='회의 날짜. YYYY-MM-DD 형식.')
    attendees: list[Annotated[str, Field(max_length=20)]] = Field(description="참여자 명단. ex) ['김팀장', '이대리', '박사원']")
    decision: str = Field(description='확정된 결정 사항.')
    raw_text: str = Field(description='입력 받은 회의록 그대로의 원문.')
    todoitems: list[TodoCreate] = Field(
        default_factory=list,
        description='회의 중 발생한 할 일. 담당자나 마감일이 없으면 null.'
    )
    next_meeting: Optional[date] = Field(
        default=None,
        description='다음 회의 날짜.'
    )

    @model_validator(mode='after')
    def check_attendees(self):
        if len(self.attendees) != len(set(self.attendees)):
            raise ValueError('참석자 명단에 중복된 이름이 있습니다.')
        
        for todo in self.todoitems:
            if todo.assignee_name and todo.assignee_name not in self.attendees:
                raise ValueError(f'담당자 {todo.assignee_name} 가 회의 참석자 목록에 없습니다.')
        return self

class MeetingRead(BaseModel):
    id: int
    title: str
    meeting_date: date
    attendees: list[Annotated[str, Field(max_length=20)]]
    decision: str
    raw_text: str
    todoitems: list[TodoRead]
    next_meeting: Optional[date]