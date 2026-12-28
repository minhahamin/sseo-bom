import type { Kind } from './api'

/** 광고주가 바꿔 써야 하는 자리. 남아 있으면 등록을 막는다. */
export const BLANK = '○○'

type Template = { description: string; notice: string; guide: string }

const guide = (first: string, second: string) => [
  '- 글 제목이나 첫 부분에 "[협찬] 제품·서비스와 포인트를 제공받아 작성"이라고 밝혀 주세요.',
  `- ${first}`,
  `- ${second}`,
  '- 좋았던 점과 아쉬운 점을 솔직하게 적어 주세요.',
  '- 직접 찍은 사진 3장 이상, 본문 500자 이상으로 작성해 주세요.',
].join('\n')

export const TEMPLATES: Record<Kind, Template> = {
  visit: {
    description: '○○ 매장의 대표 메뉴·서비스를 체험하실 분을 찾습니다.\n제공 내역: ○○',
    notice: '방문 가능 시간: ○○\n예약 방법: 방문 ○○일 전까지 연락해 주세요.\n제공 범위를 넘는 금액은 직접 결제합니다.',
    guide: guide('매장 위치와 찾아가는 길, 주차 여부를 알려 주세요.', '이용한 메뉴·서비스와 매장 분위기를 소개해 주세요.'),
  },
  delivery: {
    description: '○○ 제품을 직접 써 보실 분을 찾습니다.\n제공 내역: ○○ 1개',
    notice: '선정 발표 뒤 ○○일 안에 발송합니다.\n배송지가 잘못 적혀 반송되면 다시 보내기 어렵습니다.',
    guide: guide('제품을 받은 모습과 구성품을 보여 주세요.', '실제 생활에서 ○○일 이상 사용한 장면을 담아 주세요.'),
  },
  class: {
    description: '○○ 원데이 클래스에 참여하실 분을 찾습니다.\n진행 시간: 약 ○○분',
    notice: '시작 10분 전까지 도착해 주세요.\n준비물: ○○\n일정이 시작된 뒤에는 취소할 수 없고, 불참하면 노쇼로 기록됩니다.',
    guide: guide('클래스에서 배운 내용과 진행 순서를 소개해 주세요.', '직접 만든 결과물이나 참여한 모습을 담아 주세요.'),
  },
  online: {
    description: '○○ 앱·서비스를 써 보실 분을 찾습니다.\n제공 내역: ○○ 이용권',
    notice: '선정 뒤 이용권 코드를 ○○로 보내 드립니다.\n사용 방법: ○○\n이용 기간: 등록일부터 ○○일',
    guide: guide('가입부터 사용까지의 과정을 화면 캡처와 함께 보여 주세요.', '자주 쓴 기능과 도움이 된 상황을 적어 주세요.'),
  },
}

const FIELDS = ['description', 'notice', 'guide'] as const

/** 비어 있거나 이전 템플릿 그대로인 칸만 바꾼다. 직접 쓴 내용은 남긴다. */
export function applyTemplate<T extends Template & { kind: Kind }>(form: T, kind: Kind): T {
  const next = { ...form, kind }
  for (const field of FIELDS) {
    if (!form[field] || form[field] === TEMPLATES[form.kind][field]) next[field] = TEMPLATES[kind][field]
  }
  return next
}
