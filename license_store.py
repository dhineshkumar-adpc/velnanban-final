"""Microsoft Store subscription license check (MSIX build-ல மட்டும் வேலை செய்யும்).
pip install winsdk  — requirements.txt-ல சேர்க்கவும்.
Store-ல இல்லாம (plain exe / dev run) run ஆனா graceful-ஆ False திருப்பும்."""
import asyncio

ADDON_STORE_ID = "9N74B7W37R5C"  # velnanban.pro.monthly add-on-ன் Store ID


def is_subscription_active() -> bool:
    """True என்றால் Store subscription add-on active. MSIX அல்லாத build-ல எப்போதும் False."""
    try:
        from winsdk.windows.services.store import StoreContext
    except Exception:
        return False          # winsdk இல்லை / MSIX இல்லாம run ஆகுது

    async def _check():
        ctx = StoreContext.get_default()
        result = await ctx.get_app_and_optional_store_products_async(["Durable"], [])
        for product in result.products.values():
            if product.store_id == ADDON_STORE_ID:
                lic = await ctx.get_store_product_license_async_(product.store_id) \
                    if hasattr(ctx, "get_store_product_license_async_") else None
                # நேரடி எளிய வழி: app license-லேயே add-on active-ஆ இருக்கான்னு பாரு
        app_lic = await ctx.get_app_license_async()
        for sku_id, sku in app_lic.add_on_licenses.items():
            if sku.is_active:
                return True
        return False

    try:
        return asyncio.run(_check())
    except Exception:
        return False           # network/Store service பிரச்சனை என்றால் fail-safe False


def require_subscription_or_trial(trial_days_used: int, trial_limit: int = 7) -> tuple[bool, str]:
    """Settings/app.py-ல call செய்ய: (அனுமதியா, காரணம்)."""
    if is_subscription_active():
        return True, "Subscription active"
    if trial_days_used < trial_limit:
        return True, f"Free trial — {trial_limit - trial_days_used} நாள் மீதி"
    return False, "Trial முடிஞ்சது. Microsoft Store-ல subscription வாங்கு."
