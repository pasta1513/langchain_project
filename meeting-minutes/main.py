# CLI 테스트 루프 파일
from dotenv import load_dotenv

load_dotenv()

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent import build_agent

def main():
    agent = build_agent(checkpointer=InMemorySaver())
    config = {'configurable':{'thread_id':'user_id'}}
    print('회의록 비서입니다. 저장할 회의록 원문을 입력해주세요. 종료는 q')

    while True:
        user_input = input('나 > ')
        if user_input in ('q', 'quit', 'exit'):
            break
        if not user_input:
            continue

        interrupt = run(agent, {'messages':[{'role':'user', 'content':user_input}]}, config)
        while interrupt:
            decisions = []
            for req in interrupt.value['action_requests']:
                print(f'\n[승인 필요] {req['description']}')
                while True:
                    answer = input('승인(y) / 거절(n) > ').lower()
                    if answer in ('y', 'n'):    # y, n 이외의 입력값이 들어오면 다시 받기
                        break   # while만 빠져나올 수 있게 while로 따로 묶어주기!
                if answer == 'y':
                    decisions.append({'type':'approve'})
                elif answer == 'n':
                    reject_msg = input('거절 사유를 입력해주세요. > ')
                    decisions.append({'type':'reject', 'message':reject_msg})

            interrupt = run(agent, Command(resume={'decisions':decisions}), config)

def run(agent, payload, config):
    interrupt = None
    for chunk in agent.stream(payload, config):
        for key, value in chunk.items():
            # print(f'key: {key}\nvalue: {value}')
            if key == '__interrupt__':
                interrupt = value[0]
                continue

            for msg in (value or {}).get('messages', []):
                # print(f'{key}: {msg.text}')
                if key == 'tools':
                    # print(f'\n{msg.text}')
                    pass
                elif msg.tool_calls:
                    for call in msg.tool_calls:
                        # print(f'\n[도구 호출] {call['name']} \n[인자] {call['args']}')
                        pass
                else:
                    print(f'\n비서 > {msg.text}')
    return interrupt

if __name__ == '__main__':
    main()