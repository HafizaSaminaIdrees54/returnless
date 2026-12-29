# Widget integration

The customer widget is a separate build from the merchant portal. After building it, host `dist/returnless-widget.js` from your storefront CDN and use the snippet surfaced in **Account & integration**.

```html
<script async src="https://cdn.yourstore.com/returnless-widget.js"></script>
<returnless-fit
  store-key="rl_your_public_store_key"
  product-sku="YOUR-SKU"
  api-url="https://api.your-returnless-domain.com/api/v1">
</returnless-fit>
```

The widget dispatches `returnless:recommend` with recommendation data. You can also set an `onRecommend` property on the `<returnless-fit>` element. It stores voluntary fit details in browser local storage and provides an in-widget clearing action.

For local acceptance testing, sign up a merchant, then replace `REPLACE_WITH_STORE_KEY` in `frontend/customer-widget/demo/product-page.html` with the key from Account & integration. The supplied seeded product uses SKU `OXF-001`.
