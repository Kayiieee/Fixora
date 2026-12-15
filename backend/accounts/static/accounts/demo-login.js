const fillDemoAccount = document.getElementById('fill-demo-account');

fillDemoAccount.addEventListener('click', () => {
    const form = fillDemoAccount.form;
    form.elements.namedItem('username').value = fillDemoAccount.dataset.username;
    form.elements.namedItem('password').value = fillDemoAccount.dataset.password;
    document.getElementById('demo-account-status').textContent = 'Demo account filled in. Select Sign in to continue.';
});
