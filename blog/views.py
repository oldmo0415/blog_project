from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count
from django.http import JsonResponse
from .models import Post, Comment, Reaction, EMOJI_CHOICES
from .forms import RegisterForm, LoginForm, PostForm, ProfileForm, CommentForm


def register_view(request):
    if request.user.is_authenticated:
        return redirect('post_list')
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, '注册成功，欢迎！')
            return redirect('post_list')
    else:
        form = RegisterForm()
    return render(request, 'blog/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('post_list')
    if request.method == 'POST':
        form = LoginForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, '登录成功！')
            return redirect('post_list')
    else:
        form = LoginForm()
    return render(request, 'blog/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, '已退出登录。')
    return redirect('post_list')


def post_list(request):
    posts = Post.objects.select_related('author__profile') \
        .annotate(comment_count=Count('comments')) \
        .all()
    return render(request, 'blog/post_list.html', {'posts': posts})


def post_detail(request, pk):
    post = get_object_or_404(
        Post.objects.select_related('author__profile'), pk=pk
    )
    comments = post.comments.select_related('user__profile').all()
    comment_form = CommentForm()
    user_has_liked = post.likes.filter(id=request.user.id).exists() if request.user.is_authenticated else False
    user_reaction = Reaction.objects.filter(user=request.user, post=post).first() if request.user.is_authenticated else None
    reaction_counts = {}
    for emoji_code, _ in EMOJI_CHOICES:
        reaction_counts[emoji_code] = post.reactions.filter(emoji=emoji_code).count()

    if request.method == 'POST':
        if 'comment_submit' in request.POST:
            if not request.user.is_authenticated:
                messages.warning(request, '请先登录再评论。')
                return redirect('login')
            comment_form = CommentForm(request.POST)
            if comment_form.is_valid():
                comment = comment_form.save(commit=False)
                comment.post = post
                comment.user = request.user
                comment.save()
                messages.success(request, '评论发表成功！')
                return redirect('post_detail', pk=post.pk)
        elif 'like_toggle' in request.POST:
            if not request.user.is_authenticated:
                return JsonResponse({'status': 'error', 'message': '请先登录'})
            if user_has_liked:
                post.likes.remove(request.user)
                liked = False
            else:
                post.likes.add(request.user)
                liked = True
            return JsonResponse({'status': 'ok', 'liked': liked, 'count': post.total_likes()})

    context = {
        'post': post,
        'comments': comments,
        'comment_form': comment_form,
        'user_has_liked': user_has_liked,
        'user_reaction': user_reaction,
        'reaction_counts': reaction_counts,
        'emoji_choices': EMOJI_CHOICES,
    }
    return render(request, 'blog/post_detail.html', context)


@login_required
def post_create(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, '文章发布成功！')
            return redirect('post_list')
    else:
        form = PostForm()
    return render(request, 'blog/post_create.html', {'form': form})


@login_required
def add_reaction(request, pk):
    if request.method == 'POST':
        post = get_object_or_404(Post, pk=pk)
        emoji = request.POST.get('emoji')
        if emoji in dict(EMOJI_CHOICES):
            Reaction.objects.update_or_create(
                user=request.user, post=post,
                defaults={'emoji': emoji}
            )
            reaction_counts = {}
            for code, _ in EMOJI_CHOICES:
                reaction_counts[code] = post.reactions.filter(emoji=code).count()
            user_emoji = emoji
            return JsonResponse({'status': 'ok', 'reaction_counts': reaction_counts, 'user_emoji': user_emoji})
    return JsonResponse({'status': 'error'})


@login_required
def profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, request.FILES, instance=request.user.profile)
        if form.is_valid():
            form.save()
            messages.success(request, '个人资料已更新！')
            return redirect('profile')
    else:
        form = ProfileForm(instance=request.user.profile)
    return render(request, 'blog/profile.html', {'form': form})
