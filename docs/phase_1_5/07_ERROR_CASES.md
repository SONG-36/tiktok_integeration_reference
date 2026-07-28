# Error Cases

- 未连接账号: publish validation returns `AUTHORIZATION_NOT_FOUND` or `AUTHORIZATION_NOT_ACTIVE`.
- 授权过期: `AUTHORIZATION_EXPIRED`.
- 授权被撤销: `AUTHORIZATION_REVOKED`.
- 缺少发布 scope: `MISSING_SCOPE`.
- 商品下架: `PRODUCT_NOT_ACTIVE`.
- 商品不属于店铺: `PRODUCT_SHOP_MISMATCH`.
- 内容未审核: `CONTENT_NOT_APPROVED`.
- 视频文件不存在: `VIDEO_FILE_MISSING`, except explicitly marked `MOCK_SEED`.
- 重复提交: existing task is returned by idempotency key.
- 非法状态转换: `409 ILLEGAL_PUBLISH_STATUS_TRANSITION`.
- 上传失败: Mock failure sets `FAILED`, error code, and error message.
- 平台处理中: `PROCESSING` is not shown as published.
- 发布失败: retry allowed only from `FAILED`.
- 数据尚未同步: UI shows `暂不可获取`, not `0`.
- 指标不可获取: product clicks, carts, orders, GMV show `当前权限或接口未接入`.
- 数据删除失败: second confirmation missing returns `SECOND_CONFIRMATION_REQUIRED`.
- 数据库写入失败: transaction rollback happens through session handling; no traceback is returned by AppError paths.
- Mock 控制在非开发环境被访问: route is not registered and returns `404`.

## Known Lying Risks

- Mock authorization could be mistaken for real authorization.
- Creating a task could be mistaken for successful publishing.
- `PROCESSING` could be mistaken for `PUBLISHED`.
- Selecting a product could be mistaken for real platform product attachment.
- Unsynced metrics could be shown as `0`.
- System-calculated engagement rate could be mistaken for platform-returned data.
- Local products could be mistaken for valid platform products.
- Mock IDs could be mistaken for real platform IDs.
