# 에이전트 생성 파일

from datetime import date

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, dynamic_prompt, ModelRequest

from llm_config import get_llm
from tools import create_meeting, get_meeting, search_meeting, search_todo, \
                    update_meeting, describe_update_meeting, update_todo, describe_update_todo, \
                    delete_meeting, describe_delete_meeting, delete_todo, describe_delete_todo

TOOLS = [create_meeting, get_meeting, search_meeting, search_todo,
         update_meeting, update_todo, delete_meeting, delete_todo]

# 문자열로 고정하지 않고 모델을 호출할 때마다 프롬프트를 새로 만듦
@dynamic_prompt
def system_prompt(request: ModelRequest):
    return f'''
        너는 회의록 관리 비서다. 오늘 날짜는 {date.today().isoformat()}이다.
        - 사용자가 회의록 원문을 주면 create_meeting으로 구조화하여 저장한다.
        - 회의 id를 모르면 search_meeting으로 먼저 찾아본다. id를 절대 추측하지 않는다.
        - '지난주', '이번 달' 같은 표현은 오늘 날짜 기준으로 YYYY-MM-DD로 바꿔서 도구에 넣는다.
        - 도구 결과에 없는 내용은 지어내지 않는다.
        - 답변은 한국어로 간결하게 한다.
    '''

def build_agent(checkpointer=None):
    return create_agent(
        model=get_llm(),
        tools=TOOLS,
        middleware=[
            system_prompt,
            HumanInTheLoopMiddleware(interrupt_on={
                'update_meeting': {'allowed_decisions':['approve', 'edit', 'reject'],
                                   'description':describe_update_meeting},
                'delete_meeting': {'allowed_decisions':['approve', 'reject'],
                                   'description':describe_delete_meeting},
                'update_todo': {'allowed_decisions':['approve', 'edit', 'reject'],
                                'description':describe_update_todo},
                'delete_todo': {'allowed_decisions':['approve', 'reject'],
                                'description':describe_delete_todo}
            })
        ],
        checkpointer=checkpointer
    )