import { DocsContainer } from "@/components/docs/docs-ui";
import { PolicyCallout } from "@/components/policy";
import routeMap from "@/constants/route-map";
import { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "알림 등록하기 - 치직 문서",
};

export default function NotificationsPage() {
  return (
    <DocsContainer title="2. 알림 등록하기">
      <PolicyCallout className="my-0">
        알림 추가, 수정, 삭제 등 모든 설정은 <strong>치직 대시보드</strong>에서
        합니다. 디스코드 슬래시 명령어는 지원하지 않습니다.
      </PolicyCallout>

      <h2>대시보드에서 알림 추가</h2>
      <ol>
        <li>
          <Link href={routeMap.DASHBOARD.HOME} target="_blank">
            치직 대시보드
          </Link>
          에 디스코드 계정으로 로그인합니다.
        </li>
        <li>
          <strong>내 서버</strong> 목록에서 알림을 등록할 서버를 누릅니다.
          서버가 많다면 검색창에 서버 이름을 입력해 찾을 수 있습니다.
        </li>
        <PolicyCallout variant="warning" title="서버가 보이지 않나요?">
          대시보드에는 내가 관리자 권한을 가진 서버만 나옵니다. 디스코드에서
          해당 서버의 관리자 권한이 있는지 확인해 주세요.
        </PolicyCallout>
        <li>
          알림 목록 위의 <strong>알림 추가</strong> 버튼을 눌러 알림 추가 창을
          엽니다.
        </li>
        <li>
          <strong>치지직 채널 주소 또는 ID</strong>를 입력하고, 알림을 받을{" "}
          <strong>디스코드 채널</strong>을 고릅니다. 오른쪽(좁은 화면에서는
          아래쪽) 미리보기에서 알림이 어떻게 보일지 바로 확인할 수 있습니다.
        </li>
        <PolicyCallout variant="info" title="채널 주소와 ID는 어디서 찾나요?">
          <p className="mb-2">
            치지직 채널이나 라이브 페이지의 <strong>주소</strong>를 그대로 붙여
            넣으세요.
          </p>
          <div className="bg-secondary p-3 rounded-md font-mono text-xs break-all border border-border">
            https://chzzk.naver.com/
            <span className="text-primary font-bold">
              0123456789abcdef0123456789abcdef
            </span>
            <br />
            https://chzzk.naver.com/live/
            <span className="text-primary font-bold">
              0123456789abcdef0123456789abcdef
            </span>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            주소의 마지막 부분인 32자리 고유 ID만 입력해도 됩니다. 위 예시라면{" "}
            <code className="break-all">0123456789abcdef0123456789abcdef</code>
            입니다. 닉네임으로는 등록할 수 없습니다.
          </p>
        </PolicyCallout>
      </ol>

      <h2>테스트 및 확인</h2>
      <ol>
        <li>
          창 아래의 <strong>알림 추가</strong> 버튼을 눌러 저장합니다.
        </li>
        <PolicyCallout variant="warning" title="알림 추가에 실패했나요?">
          <Link href={routeMap.DOCS.TROUBLESHOOTING} target="_blank">
            문제 해결 가이드
          </Link>
          를 참고해주세요.
        </PolicyCallout>
        <li>
          알림 목록에 새 알림이 생기면 <strong>테스트 알림 보내기</strong>를
          누릅니다. 모바일에서는 알림 오른쪽의 <strong>⋯</strong> 메뉴에
          있습니다. 알림이 많다면 검색창에 채널 이름이나 ID를 입력해 찾을 수
          있습니다.
        </li>
        <li>
          디스코드 채널에{" "}
          <code>관리자의 요청에 따라 전송된 테스트 알림입니다.</code>라는
          메시지가 오면 설정이 끝난 것입니다.
        </li>
        <PolicyCallout variant="warning" title="메시지가 오지 않나요?">
          <Link href={routeMap.DOCS.TROUBLESHOOTING} target="_blank">
            문제 해결 가이드
          </Link>
          를 참고해주세요.
        </PolicyCallout>
      </ol>
    </DocsContainer>
  );
}
