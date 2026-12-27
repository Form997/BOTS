"""Vietnamese dialogue presentation over committed synthetic Sun state.

No language model, speech cloning, or real sensor input. Only named intentions.
"""
from DCL.life import LifeError

INTENTS = ('hello','status','mission','memory','mild','warm','unknown','stop')


def describe_status(s):
    life=s['life']
    if life['stopped']:
        return 'Phiên thử nghiệm của tui đã dừng rồi nghen. Tui hổng nhận thêm tín hiệu nữa.'
    if life['states']['resting']:
        return 'Tui nghỉ chút nghen. Khi đủ điều kiện, tui làm tiếp.'
    if life['tick']==0:
        return 'Tui là Mặt Trời đây. Cậu cứ ghé chơi, mình làm quen từ từ nghen.'
    if life['senses']['warmth'] is None:
        return 'Tui chưa biết ở đây nóng hay mát, nên hổng đoán bừa đâu nghen.'
    return 'Tui đang làm việc bình thường nè. Mọi điều tui cảm nhận ở đây đều trong môi trường mô phỏng.'


def describe_mission(task):
    phase=task['phase']
    return {
        'pending':'Tui đang chờ bắt đầu nhiệm vụ quan sát.',
        'working':'Tui đã ghi nhận bước quan sát, đang thực hiện nhiệm vụ theo điều kiện được cấp.',
        'waiting':'Tui đang chờ đủ điều kiện để ghi nhận bước kế tiếp.',
        'paused':'Tui tạm nghỉ nhiệm vụ, đợi đủ điều kiện rồi mới làm tiếp nghen.',
        'completed':'Tui đã ghi nhận đủ bằng chứng và đạt tiêu chí của nhiệm vụ này rồi.',
        'stopped':'Nhiệm vụ đã dừng, tui hổng báo hoàn thành.',
        'timed_out':'Đã hết ngân sách thời gian mà nhiệm vụ chưa đạt, nên tui hổng báo thành công.',
        'rejected':'Tiêu chí chấp nhận chưa đạt, tui hổng thể báo đã hoàn thành.',
        'failed':'Nhiệm vụ có lỗi thực thi, tui chưa thể xác nhận kết quả.',
    }.get(phase,'Tui chưa biết kết quả nhiệm vụ.')


def respond(session, intent, expected=None):
    if intent not in INTENTS:
        raise LifeError('Unsupported dialogue intent.')
    s=session.status()
    events=[]
    if intent in ('hello','mild','warm','unknown','stop'):
        if expected is None:
            raise LifeError('Trace precondition required.')
        if intent=='stop':
            result=session.stop(expected)
        else:
            signals={
                'hello':{'greeting':1},
                'mild':{'warmth':50,'food_near':1,'water_near':1},
                'warm':{'warmth':90,'food_near':1,'water_near':1},
                'unknown':{},
            }[intent]
            result=session.advance(expected,signals)
        s=result['status']
        events=result['life_events']
        if intent=='hello' and 'acknowledge_greeting' in events:
            reply='Nè, chào cậu! Tui nhận được lời chào rồi nghen. Mình làm quen từ từ ha.'
        elif intent=='stop':
            reply='Tui đã nhận lệnh dừng. Phiên này không thể chạy tiếp.'
        else:
            reply=describe_status(s)
    elif intent=='status':
        reply=describe_status(s)
    elif intent=='mission':
        reply=describe_mission(s['task'])
    else:
        rows=session.memory()['records']
        if not rows:
            reply='Chưa có biên nhận nào để nhớ lại hết, cậu ơi.'
        else:
            reply='Tui có ghi nhận dữ liệu quan sát trong kho ký ức thử nghiệm. Đã đối chiếu lịch sử thực thi, chớ chưa xác minh điều kiện ngoài đời.'
    return {'reply':reply,'source':'synthetic_environment','intent':intent,
            'status':s,'projection':session.projection(),'events':events}
