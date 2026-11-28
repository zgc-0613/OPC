SET NAMES utf8mb4;
START TRANSACTION;
-- Six website entries reviewed 2026-11-13. Existing rows remain unchanged.
INSERT INTO platform_sites (source_key,name,url,category,owner,services,summary,domain,favicon_url,sort_order,placeholder_logo_path,status,verification_status,source_batch) VALUES
  ('opc-nav-20261113-baidu','百度智能云 OPC 生态平台','https://opc.baidu.com/','资讯聚合 & 全国通用平台','百度智能云','园区、政策、服务、投资、活动与 OPC 商城','连接一人企业与城市园区、产业项目和经营资源，可按地区查找合作园区与支持政策。','opc.baidu.com','https://bce.bdstatic.com/img/favicon.ico',38,NULL,'published','pending','opc-nav-20261113'),
  ('opc-nav-20261113-sparkdata','数花 OPC 创业服务平台','https://www.sparkdata.cn/','资讯聚合 & 全国通用平台','数花科技','AI 工具、模型、智能体、供需对接与经营服务','数花 OPC 业务官网，介绍个人创业所需的 AI 工具、业务对接、获客及收款服务。','sparkdata.cn','https://www.sparkdata.cn/assets/favicon.png',39,NULL,'published','pending','opc-nav-20261113'),
  ('opc-nav-20261113-opczhongguo','OPC 中国 · 企业 AI 协作平台','https://opczhongguo.com/','资讯聚合 & 全国通用平台',NULL,'企业 AI 需求对接、专业能力展示、社区共建','连接具备 AI 应用能力的 OPC 从业者与有实际需求的企业，提供协作与交付入口。','opczhongguo.com','https://opczhongguo.com/favicon.png',40,NULL,'published','pending','opc-nav-20261113'),
  ('opc-nav-20261113-opcventure','OPC 创业之家','https://www.opcventure.com/','资讯聚合 & 全国通用平台',NULL,'政策、资讯、创业故事、社区与工具','面向一人公司创业者的学习交流入口，汇集各地 OPC 政策与社区资源。','opcventure.com','https://www.opcventure.com/favicon.ico',41,NULL,'published','pending','opc-nav-20261113'),
  ('opc-nav-20261113-joinopc','Joinopc · 一人公司 AI 研修平台','https://joinopc.com/','资讯聚合 & 全国通用平台（垂直赛道）',NULL,'AI 创业课程、互动练习与创业陪跑','面向一人公司的 AI 创业学习平台；网站标注为内测，提供免费线上课程入口。','joinopc.com','https://joinopc.com/joinopc-icon.png',42,NULL,'published','pending','opc-nav-20261113'),
  ('opc-nav-20261113-originai','北京亦庄 Origin AI 游戏 OPC 社区','https://origingame.dev/opc?hl=zh','地方独立一站式平台',NULL,'AI 游戏创作、孵化信息与创业支持','面向 AI 游戏创作者的亦庄 OPC 社区入口；网站标注申请即将开放。','origingame.dev','https://origingame.dev/favicon.svg',43,NULL,'published','pending','opc-nav-20261113') ON DUPLICATE KEY UPDATE source_key=source_key;
COMMIT;
